"""Bộ dữ liệu giả cỡ nhỏ, cùng cấu trúc 12 tệp nguồn. Mỗi bệnh nhân là MỘT tình huống có đáp án tính tay.

Không chép dòng nào từ MIMIC. Nhờ vậy kiểm thử chạy được trên GitHub Actions mà không cần tải dữ liệu.
"""
import csv
import gzip
from pathlib import Path

COT = {
    "hosp/patients": "subject_id,gender,anchor_age,anchor_year,anchor_year_group,dod",
    "hosp/admissions": "subject_id,hadm_id,admittime,dischtime,deathtime,admission_type,admit_provider_id,admission_location,"
                       "discharge_location,insurance,language,marital_status,race,edregtime,edouttime,hospital_expire_flag",
    "hosp/transfers": "subject_id,hadm_id,transfer_id,eventtype,careunit,intime,outtime",
    "hosp/services": "subject_id,hadm_id,transfertime,prev_service,curr_service",
    "hosp/diagnoses_icd": "subject_id,hadm_id,seq_num,icd_code,icd_version",
    "hosp/d_icd_diagnoses": "icd_code,icd_version,long_title",
    "hosp/drgcodes": "subject_id,hadm_id,drg_type,drg_code,description,drg_severity,drg_mortality",
    "hosp/prescriptions": "subject_id,hadm_id,pharmacy_id,poe_id,poe_seq,order_provider_id,starttime,stoptime,drug_type,drug,"
                          "formulary_drug_cd,gsn,ndc,prod_strength,form_rx,dose_val_rx,dose_unit_rx,form_val_disp,form_unit_disp,"
                          "doses_per_24_hrs,route",
    "hosp/labevents": "labevent_id,subject_id,hadm_id,specimen_id,itemid,order_provider_id,charttime,storetime,value,valuenum,"
                      "valueuom,ref_range_lower,ref_range_upper,flag,priority,comments",
    "hosp/d_labitems": "itemid,label,fluid,category",
    "icu/icustays": "subject_id,hadm_id,stay_id,first_careunit,last_careunit,intime,outtime,los",
    "icu/chartevents": "subject_id,hadm_id,stay_id,caregiver_id,charttime,storetime,itemid,value,valuenum,valueuom,warning",
}
CAP_CUU, HEN, THEO_DOI = "EW EMER.", "ELECTIVE", "EU OBSERVATION"


def tao_bang():
    """Trả về {tên tệp: [dict]} – kiểm thử có thể sửa vài dòng trước khi ghi ra đĩa."""
    b = {ten: [] for ten in COT}

    def bn(sid, tuoi=60, dod=""):
        b["hosp/patients"].append(dict(subject_id=sid, gender="F" if sid % 2 else "M", anchor_age=tuoi, anchor_year=2150,
                                       anchor_year_group="2011 - 2013", dod=dod))

    def luot(sid, hadm, vao, ra, loai=CAP_CUU, noi_ra="HOME", chet="", ed=("", ""), dx=(("I10", 10),)):
        b["hosp/admissions"].append(dict(
            subject_id=sid, hadm_id=hadm, admittime=vao, dischtime=ra, deathtime=chet, admission_type=loai,
            admission_location="EMERGENCY ROOM", discharge_location=noi_ra, insurance="Medicare", language="ENGLISH",
            marital_status="MARRIED", race="WHITE", edregtime=ed[0], edouttime=ed[1], hospital_expire_flag=1 if chet else 0))
        b["hosp/services"].append(dict(subject_id=sid, hadm_id=hadm, transfertime=vao, curr_service="MED"))
        for i, (ma, pb) in enumerate(dx, 1):
            b["hosp/diagnoses_icd"].append(dict(subject_id=sid, hadm_id=hadm, seq_num=i, icd_code=ma, icd_version=pb))
        if ed[0]:
            chuyen(sid, hadm, "ed", "Emergency Department", *ed)
        chuyen(sid, hadm, "admit", "Medicine", vao, ra)
        chuyen(sid, hadm, "discharge", "", ra, "")

    def chuyen(sid, hadm, loai, khoa, vao, ra):
        b["hosp/transfers"].append(dict(subject_id=sid, hadm_id=hadm, transfer_id=9000 + len(b["hosp/transfers"]),
                                        eventtype=loai, careunit=khoa, intime=vao, outtime=ra))

    def xn(sid, hadm, gio, gia_tri="4.0", thap="3.5", cao="5.0", co="", itemid=50971):
        i = 1 + len(b["hosp/labevents"])
        b["hosp/labevents"].append(dict(labevent_id=i, subject_id=sid, hadm_id=hadm, specimen_id=i, itemid=itemid, charttime=gio,
                                        value=gia_tri, valuenum=gia_tri if gia_tri != "___" else "", valueuom="mEq/L",
                                        ref_range_lower=thap, ref_range_upper=cao, flag=co, priority="ROUTINE"))

    def thuoc(sid, hadm, duoc, ten, loai="MAIN", lieu="1", bat_dau="2150-01-01 10:00:00", dung="2150-01-02 10:00:00", duong="PO"):
        b["hosp/prescriptions"].append(dict(subject_id=sid, hadm_id=hadm, pharmacy_id=duoc, starttime=bat_dau, stoptime=dung,
                                            drug_type=loai, drug=ten, dose_val_rx=lieu, dose_unit_rx="mg", doses_per_24_hrs="1", route=duong))

    def icu(sid, hadm, stay, vao, ra, los, khoa="Medical Intensive Care Unit (MICU)"):
        b["icu/icustays"].append(dict(subject_id=sid, hadm_id=hadm, stay_id=stay, first_careunit=khoa, last_careunit=khoa,
                                      intime=vao, outtime=ra, los=los))

    def do(sid, hadm, stay, itemid, gia_tri):
        b["icu/chartevents"].append(dict(subject_id=sid, hadm_id=hadm, stay_id=stay, charttime="2150-01-01 12:00:00", itemid=itemid,
                                         value=gia_tri, valuenum=gia_tri))

    # 1. Hai hadm_id cách nhau 15 phút: một đợt điều trị, KHÔNG phải tái nhập viện
    bn(1)
    luot(1, 101, "2150-01-01 02:00:00", "2150-01-01 11:45:00", THEO_DOI, "")
    luot(1, 102, "2150-01-01 12:00:00", "2150-01-05 12:00:00", "DIRECT EMER.")
    # 2. Quay lại đúng 30 ngày: có tính.   3. Quá 30 ngày 1 phút: không tính
    bn(2)
    luot(2, 201, "2150-01-01 08:00:00", "2150-01-03 08:00:00")
    luot(2, 202, "2150-02-02 08:00:00", "2150-02-04 08:00:00")
    bn(3)
    luot(3, 301, "2150-01-01 08:00:00", "2150-01-03 08:00:00")
    luot(3, 302, "2150-02-02 08:01:00", "2150-02-04 08:00:00")
    # 4. Quay lại theo hẹn sau 10 ngày: tính vào "mọi lý do", không tính vào "ngoài kế hoạch"
    bn(4)
    luot(4, 401, "2150-01-01 08:00:00", "2150-01-03 08:00:00")
    luot(4, 402, "2150-01-13 08:00:00", "2150-01-15 08:00:00", HEN)
    # 5. Tự ý ra viện rồi quay lại hôm sau: loại khỏi mẫu số
    bn(5)
    luot(5, 501, "2150-01-01 08:00:00", "2150-01-02 08:00:00", noi_ra="AGAINST ADVICE")
    luot(5, 502, "2150-01-03 08:00:00", "2150-01-05 08:00:00")
    # 6. Tử vong 18:00 nhưng dischtime ghi 00:00 cùng ngày: thời gian nằm viện tính tới giờ tử vong
    bn(6, dod="2150-01-03")
    luot(6, 601, "2150-01-01 18:00:00", "2150-01-03 00:00:00", noi_ra="DIED", chet="2150-01-03 18:00:00")
    # 7. Tử vong 20 ngày sau ra viện
    bn(7, dod="2150-01-23")
    luot(7, 701, "2150-01-01 08:00:00", "2150-01-03 08:00:00")
    # 8. Lượt chỉ theo dõi rồi 5 ngày sau nằm viện: lượt theo dõi không vào mẫu số
    bn(8)
    luot(8, 801, "2150-01-01 08:00:00", "2150-01-01 20:00:00", THEO_DOI, "")
    luot(8, 802, "2150-01-06 08:00:00", "2150-01-08 08:00:00")
    # 9. Xét nghiệm trống hadm_id ở bốn bối cảnh khác nhau
    bn(9)
    luot(9, 901, "2150-01-01 10:00:00", "2150-01-04 10:00:00", ed=("2150-01-01 06:00:00", "2150-01-01 11:00:00"))
    chuyen(9, "", "ed", "Emergency Department", "2150-03-01 08:00:00", "2150-03-01 14:00:00")
    xn(9, "", "2150-01-02 06:00:00")                              # đang nằm viện
    xn(9, "", "2150-01-01 07:00:00", "6.0", co="abnormal")        # ở cấp cứu trước khi nhập viện, cao hơn ngưỡng
    xn(9, "", "2150-03-01 09:00:00")                              # khám cấp cứu rồi về
    xn(9, "", "2150-04-01 09:00:00", "5.2")                       # ngoại trú, vượt ngưỡng dù thiếu cờ abnormal
    xn(9, 901, "2150-01-03 06:00:00", "4.0", "", "")              # thiếu khoảng tham chiếu: không kết luận
    xn(9, 901, "2150-01-03 06:00:00", "___")                      # giá trị bị ẩn: không kết luận
    # 10. LACE đủ bốn thành phần: L 5 ngày = 4; A cấp cứu = 3; C = suy tim 2 + tiểu đường 1 + di căn 6 (thay ung thư) = 9 -> 5;
    #     E = 2 lần cấp cứu trong 6 tháng (lần thứ ba đã hơn 6 tháng, không tính)  ->  14 điểm
    bn(10)
    for vao, ra in (("2149-05-01 08:00:00", "2149-05-01 12:00:00"), ("2149-11-01 08:00:00", "2149-11-01 12:00:00"),
                    ("2149-12-01 08:00:00", "2149-12-01 12:00:00")):
        chuyen(10, "", "ed", "Emergency Department", vao, ra)
    luot(10, 1001, "2150-01-01 08:00:00", "2150-01-06 08:00:00", ed=("2150-01-01 05:00:00", "2150-01-01 13:00:00"),
         dx=(("I509", 10), ("E119", 10), ("C7800", 10), ("C3490", 10)))
    # 11. Cùng bệnh tăng huyết áp, một lượt mã ICD-9 (4019), một lượt mã ICD-10 (I10)
    bn(11)
    luot(11, 1101, "2150-01-01 08:00:00", "2150-01-02 08:00:00", dx=(("4019", 9),))
    luot(11, 1102, "2150-06-01 08:00:00", "2150-06-02 08:00:00", dx=(("I10", 10),))
    # 12. Mốc cấp cứu sai thứ tự (giờ vào cấp cứu sau giờ nhập viện): không tính thời gian chờ
    bn(12)
    luot(12, 1201, "2150-01-01 08:00:00", "2150-01-03 08:00:00", ed=("2150-01-01 09:00:00", "2150-01-01 12:00:00"))
    # 13. Chuyển sang bệnh viện khác: loại khỏi mẫu số
    bn(13)
    luot(13, 1301, "2150-01-01 08:00:00", "2150-01-03 08:00:00", noi_ra="ACUTE HOSPITAL")
    # 14. Thuốc: 1 y lệnh = thuốc chính + dịch pha; ống tráng đường truyền; liều dạng khoảng; giờ dừng trước giờ bắt đầu
    bn(14)
    luot(14, 1401, "2150-01-01 08:00:00", "2150-01-04 08:00:00")
    thuoc(14, 1401, 1, "Vancomycin", lieu="500-1,000", duong="IV")
    thuoc(14, 1401, 1, "0.9% Sodium Chloride", loai="BASE", lieu="250", duong="IV")
    thuoc(14, 1401, 2, "Sodium Chloride 0.9%  Flush", lieu="3-10", duong="IV")
    thuoc(14, 1401, 3, "Nystatin Oral Suspension", lieu="500,000")
    thuoc(14, 1401, 4, "Aspirin", bat_dau="2150-01-02 10:00:00", dung="2150-01-01 10:00:00")
    # 15. ICU: vào sau 3 giờ rồi vào lại; số đo bằng 0 do tháo cảm biến phải bị loại
    bn(15)
    luot(15, 1501, "2150-01-01 08:00:00", "2150-01-10 08:00:00")
    icu(15, 1501, 1, "2150-01-01 11:00:00", "2150-01-03 11:00:00", "2.0")
    icu(15, 1501, 2, "2150-01-05 08:00:00", "2150-01-06 08:00:00", "1.0")
    for v in ("80", "100", "0"):
        do(15, 1501, 1, "220045", v)

    # 16. Nằm viện rồi 5 ngày sau chỉ vào theo dõi: không phải tái nhập viện
    bn(16)
    luot(16, 1601, "2150-01-01 08:00:00", "2150-01-03 08:00:00")
    luot(16, 1602, "2150-01-08 08:00:00", "2150-01-08 20:00:00", THEO_DOI, "")
    # 17. LACE ở các mức chặn trên: xơ gan (2) và hội chứng gan thận (4) chỉ tính 4; năm lần cấp cứu tính 4; đợt trước đó 11 tháng
    #     có tính vào "12 tháng qua", đợt 14 tháng trước thì không
    bn(17)
    luot(17, 1701, "2148-11-01 08:00:00", "2148-11-03 08:00:00")
    luot(17, 1702, "2149-02-01 08:00:00", "2149-02-03 08:00:00")
    for thang in ("08", "09", "10", "11", "12"):
        chuyen(17, "", "ed", "Emergency Department", f"2149-{thang}-10 08:00:00", f"2149-{thang}-10 12:00:00")
    luot(17, 1703, "2150-01-01 08:00:00", "2150-01-09 08:00:00", HEN, dx=(("K7460", 10), ("K767", 10)))

    b["hosp/d_icd_diagnoses"] = [dict(icd_code=m, icd_version=p, long_title=t) for m, p, t in (
        ("I10", 10, "Essential (primary) hypertension"), ("4019", 9, "Unspecified essential hypertension"),
        ("I509", 10, "Heart failure, unspecified"), ("E119", 10, "Type 2 diabetes mellitus without complications"),
        ("C7800", 10, "Secondary malignant neoplasm of unspecified lung"),
        ("C3490", 10, "Malignant neoplasm of unspecified part of unspecified bronchus or lung"),
        ("K7460", 10, "Unspecified cirrhosis of liver"), ("K767", 10, "Hepatorenal syndrome"))]
    b["hosp/d_labitems"] = [dict(itemid=50971, label="Potassium", fluid="Blood", category="Chemistry")]
    b["hosp/drgcodes"] = [dict(subject_id=15, hadm_id=1501, drg_type="APR", drg_code="720", description="SEPTICEMIA",
                               drg_severity="3", drg_mortality="2")]
    return b


def ghi(bang, thu_muc: Path):
    for ten, dong in bang.items():
        tep = Path(thu_muc) / f"{ten}.csv.gz"
        tep.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(tep, "wt", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, COT[ten].split(","), restval="")
            w.writeheader()
            w.writerows(dong)
    return Path(thu_muc)
