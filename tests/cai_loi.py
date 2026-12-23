"""Kiểm tra chính bộ kiểm thử: cố ý cài từng lỗi vào bản sao của thư mục sql/, chạy lại kiểm thử và xem có bắt được không.

    python tests/cai_loi.py            (khoảng 2 phút, chỉ dùng dữ liệu giả)

Lỗi nào không bị bắt nghĩa là có một quy tắc nghiệp vụ chưa được kiểm thử bảo vệ.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent
QUAY_LAI = "COALESCE(x.next_ts <= x.disch_ts + INTERVAL '30 days' AND NOT x.next_planned"
STG, DW, MART, DQ = "01_staging.sql", "03_dw_load.sql", "04_data_marts.sql", "05_kiem_dinh.sql"
LOI = [   # (mô tả lỗi, tệp, đoạn đúng, đoạn sai)
    ("gộp đợt: ngưỡng 5 phút", STG, "> INTERVAL '1 hour'", "> INTERVAL '5 minutes'"),
    ("gộp đợt: ngưỡng 3 ngày", STG, "> INTERVAL '1 hour'", "> INTERVAL '3 days'"),
    ("đợt có theo dõi không tính là nằm viện", DW, "MAX((a.encounter_class = 'INPATIENT')::INT)", "MIN((a.encounter_class = 'INPATIENT')::INT)"),
    ("EU OBSERVATION tính là nằm viện", STG, "IN ('EU OBSERVATION', 'DIRECT OBSERVATION', 'AMBULATORY OBSERVATION')\n            THEN 'OBSERVATION'",
     "IN ('DIRECT OBSERVATION', 'AMBULATORY OBSERVATION')\n            THEN 'OBSERVATION'"),
    ("số ngày nằm bỏ qua giờ tử vong", STG, "COALESCE(deathtime, dischtime) ", "dischtime "),
    ("tái nhập viện: bỏ đúng mốc 30 ngày", DW, QUAY_LAI, QUAY_LAI.replace("<=", "<")),
    ("tái nhập viện: 31 ngày", DW, QUAY_LAI, QUAY_LAI.replace("30 days", "31 days")),
    ("tái nhập viện: tính cả theo hẹn", DW, " AND NOT x.next_planned", ""),
    ("tái nhập viện: tính cả lượt theo dõi", DW, "FROM ep WHERE is_inpatient = 1\n", "FROM ep\n"),
    ("mẫu số gồm ca tự ý ra viện", DW, "e.last_disch = 'AGAINST ADVICE'", "e.last_disch = 'X'"),
    ("mẫu số gồm ca chuyển viện", DW, "e.last_disch = 'ACUTE HOSPITAL'", "e.last_disch = 'X'"),
    ("tử vong sau ra viện: 10 ngày", DW, "x.disch_ts::DATE + 30", "x.disch_ts::DATE + 10"),
    ("biến cố gộp dùng LEAST", MART, "GREATEST(e.is_readmit_30d, e.is_death_30d)", "LEAST(e.is_readmit_30d, e.is_death_30d)"),
    ("đợt trước trong 1 tháng", DW, "INTERVAL '12 months'", "INTERVAL '1 months'"),
    ("LACE L: sai bậc 4–6 ngày", DW, "WHEN los < 7 THEN 4", "WHEN los < 5 THEN 4"),
    ("LACE A: luôn 3 điểm", DW, "CASE WHEN is_planned THEN 0 ELSE 3 END", "3"),
    ("LACE C: không chặn ở 5", DW, "diem_benh >= 4 THEN 5", "diem_benh >= 40 THEN 5"),
    ("LACE C: cộng cả ung thư lẫn di căn", DW, "b.nhom = 'ung_thu'", "b.nhom = 'x'"),
    ("LACE C: cộng cả gan nhẹ lẫn gan nặng", DW, "b.nhom = 'gan_nhe'", "b.nhom = 'x'"),
    ("LACE E: tính cả lần cấp cứu này", DW, "v.ed_in < e.contact_ts", "v.ed_in < e.disch_ts"),
    ("LACE E: 12 tháng", DW, "INTERVAL '6 months'", "INTERVAL '12 months'"),
    ("LACE E: không chặn ở 4", DW, "LEAST(ed_6m, 4)", "ed_6m"),
    ("xét nghiệm ở cấp cứu trước nhập viện bị coi là ngoại trú", STG, "BETWEEN x.first_contact_time AND", "BETWEEN x.admittime AND"),
    ("xét nghiệm trước nhập viện bị coi là nội trú", STG, "WHEN hadm_id IS NOT NULL AND charttime >= admittime THEN", "WHEN hadm_id IS NOT NULL THEN"),
    ("bỏ sót lần khám cấp cứu rồi về", STG, "AND l.charttime BETWEEN v.ed_in AND v.ed_out", "AND FALSE"),
    ("bất thường: chỉ tin cờ của nguồn", STG, "(flag_abnormal OR valuenum < ref_range_lower OR valuenum > ref_range_upper)", "(flag_abnormal)"),
    ("không kết luận được thành bình thường", STG, "CASE WHEN valuenum IS NOT NULL AND (ref_range_lower IS NOT NULL OR ref_range_upper IS NOT NULL)", "CASE WHEN TRUE"),
    ("nhịp tim nhận giá trị 0", STG, "itemid = '220045' AND v > 0", "itemid = '220045' AND v >= 0"),
    ("tính cả dịch pha là thuốc", DW, "r.drug_type <> 'BASE' AND ", ""),
    ("tính cả dung môi là thuốc", DW, " AND NOT COALESCE(d.is_diluent, FALSE)", ""),
    ("liều '500,000' không bỏ dấu phẩy", STG, "REPLACE(dose_val_rx, ',', '')", "dose_val_rx"),
    ("mốc cấp cứu sai thứ tự vẫn tính chờ", DW, "CASE WHEN NOT a.dq_ed_order THEN ROUND(EXTRACT(EPOCH FROM (a.admittime", "CASE WHEN TRUE THEN ROUND(EXTRACT(EPOCH FROM (a.admittime"),
    ("ICU: không tách lần vào lại", DW, "WHEN i.seq > 1 THEN 'Vào lại ICU'", "WHEN FALSE THEN 'x'"),
    ("ICU: nhóm 2 giờ thay vì 6 giờ", DW, "WHEN i.gio <= 6 THEN", "WHEN i.gio <= 2 THEN"),
    ("nhịp kê đơn gồm cả dung môi", MART, "FROM dw.fact_prescription WHERE is_medication = 1", "FROM dw.fact_prescription"),
    ("ngày nằm viện gồm cả lượt theo dõi", MART, "WHERE e.is_inpatient = 1;", "WHERE TRUE;"),
    ("tắt quy tắc mã ICD lạ", DQ, "WHERE x.icd_code IS NULL)", "WHERE FALSE)"),
    ("tắt quy tắc lượt chồng nhau", DQ, "a.admittime < b.admittime AND a.dischtime_eff > b.admittime", "FALSE"),
    ("tắt đối soát tệp nguồn", DQ, "SUM(ABS(source_rows - loaded_rows))", "SUM(0)"),
    ("tắt đối soát xét nghiệm", DQ, "(SELECT COUNT(*) FROM ods.hosp_labevents) -", "(SELECT COUNT(*) FROM dw.fact_lab_result) -"),
]


def kiem_thu(thu_muc):
    """True nếu bộ kiểm thử qua hết."""
    lenh = [sys.executable, "-m", "pytest", "-x", "-q", "tests/test_quy_tac.py", "tests/test_xay_kho.py"]
    return subprocess.run(lenh, cwd=thu_muc, capture_output=True).returncode == 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sot = []
    with tempfile.TemporaryDirectory() as tam:
        ban_sao = Path(tam) / "kho"
        shutil.copytree(GOC, ban_sao, ignore=shutil.ignore_patterns("data", ".git", "__pycache__", "docs", ".venv", "venv"))
        if not kiem_thu(ban_sao):
            sys.exit("Bộ kiểm thử đang hỏng sẵn khi chưa cài lỗi nào, sửa trước đã.")
        for mo_ta, tep, dung, sai in LOI:
            noi_dung = (GOC / "sql" / tep).read_text(encoding="utf-8")
            if dung not in noi_dung:
                sys.exit(f"Không còn đoạn mã để cài lỗi “{mo_ta}” trong {tep}. Cập nhật lại danh sách LOI.")
            (ban_sao / "sql" / tep).write_text(noi_dung.replace(dung, sai), encoding="utf-8")
            lot = kiem_thu(ban_sao)
            (ban_sao / "sql" / tep).write_text(noi_dung, encoding="utf-8")
            print(f"{'BỎ SÓT  ' if lot else 'bắt được'}  {mo_ta}", flush=True)
            if lot:
                sot.append(mo_ta)
    print(f"\n{len(LOI) - len(sot)}/{len(LOI)} lỗi bị phát hiện")
    sys.exit(1 if sot else 0)


if __name__ == "__main__":
    main()
