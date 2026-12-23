"""Quy trình xây kho: bản lỗi không bao giờ thay bản đang dùng, chạy lại ra cùng kết quả, quyền đọc được cấp lại."""
import threading

import psycopg2
import pytest

import du_lieu_gia
from etl import xay_kho
from etl.xay_kho import KHOA_NAP, KiemDinhThatBai


def dau_van_tay(kho):
    """Mã băm nội dung từng bảng dw và ref, không phụ thuộc thứ tự dòng."""
    bang = [r[0] for r in kho.hoi("SELECT schemaname || '.' || tablename FROM pg_tables WHERE schemaname IN ('dw', 'ref') ORDER BY 1")]
    return {b: kho.mot(f"SELECT md5(string_agg(t::TEXT, '|' ORDER BY t::TEXT)) FROM {b} t") for b in bang}


def schema_con_sot(kho):
    return kho.hoi("SELECT nspname FROM pg_namespace WHERE nspname ~ '_(moi|cu)$'")


def test_chay_lai_ra_dung_ket_qua_cu(kho_gia):
    truoc = dau_van_tay(kho_gia)
    kho_gia.xay()
    assert dau_van_tay(kho_gia) == truoc and len(truoc) == 25
    assert schema_con_sot(kho_gia) == []


def test_ma_icd_la_bi_chan_va_ban_cu_con_nguyen(kho_gia, tmp_path):
    truoc = dau_van_tay(kho_gia)
    b = du_lieu_gia.tao_bang()
    b["hosp/diagnoses_icd"][0]["icd_code"] = "XX999"
    with pytest.raises(KiemDinhThatBai, match="DX_NGOAI_TU_DIEN: 1 vi phạm"):
        kho_gia.xay(du_lieu_gia.ghi(b, tmp_path))
    assert dau_van_tay(kho_gia) == truoc
    assert schema_con_sot(kho_gia) == []
    assert kho_gia.mot("SELECT trang_thai FROM meta.etl_run ORDER BY run_id DESC LIMIT 1") == "THẤT BẠI"


def test_loi_giua_chung_cung_khong_dung_toi_ban_cu(kho_gia, tmp_path):
    truoc = dau_van_tay(kho_gia)
    b = du_lieu_gia.tao_bang()
    b["hosp/admissions"][3]["admittime"] = "không phải ngày"       # lỗi ép kiểu ở bước làm sạch
    with pytest.raises(psycopg2.Error):
        kho_gia.xay(du_lieu_gia.ghi(b, tmp_path))
    assert dau_van_tay(kho_gia) == truoc and schema_con_sot(kho_gia) == []


def test_hai_luot_chong_nhau_bi_chan(kho_gia, tmp_path):
    b = du_lieu_gia.tao_bang()
    luot = next(r for r in b["hosp/admissions"] if r["hadm_id"] == 202)
    luot["admittime"] = "2150-01-02 08:00:00"                      # lượt 202 bắt đầu khi lượt 201 chưa ra viện
    with pytest.raises(KiemDinhThatBai, match="ADM_CHONG_LAN"):
        kho_gia.xay(du_lieu_gia.ghi(b, tmp_path))


@pytest.mark.parametrize("lam_mat_dong, quy_tac", [
    ("UPDATE ods_moi.load_log SET loaded_rows = loaded_rows - 1 WHERE bang = 'hosp_labevents'", "DOI_SOAT_ODS"),
    ("DELETE FROM dw_moi.fact_lab_result WHERE labevent_id = 1", "DOI_SOAT_XET_NGHIEM"),
    ("DELETE FROM dw_moi.fact_prescription WHERE rx_row_id = 1", "DOI_SOAT_THUOC"),
    ("DELETE FROM dw_moi.fact_diagnosis WHERE hadm_id = 101", "DOI_SOAT_CHAN_DOAN"),
    ("DELETE FROM dw_moi.fact_transfer WHERE hadm_id = 101", "DOI_SOAT_CHUYEN_KHOA"),
    ("DELETE FROM dw_moi.fact_icu_stay WHERE stay_id = 1", "DOI_SOAT_ICU"),
    ("UPDATE dw_moi.fact_episode SET n_admissions = 1", "DOI_SOAT_DOT"),
])
def test_mat_dong_giua_duong_thi_bi_chan(kho_gia, monkeypatch, lam_mat_dong, quy_tac):
    """Giả lập một bước làm rơi dòng: quy tắc đối soát tương ứng phải chặn công bố."""
    goc = xay_kho.chu_thich_mart
    monkeypatch.setattr(xay_kho, "chu_thich_mart", lambda cur: (goc(cur), cur.execute(lam_mat_dong)))
    with pytest.raises(KiemDinhThatBai, match=quy_tac):
        kho_gia.xay()


def test_nguoi_doc_khong_gap_loi_trong_luc_nap_lai(kho_gia):
    """Một luồng hỏi liên tục trong khi kho được xây lại hai lần: không câu nào lỗi, số liệu không đổi."""
    dung, loi, so_lan = threading.Event(), [], []

    def doc():
        conn = psycopg2.connect(kho_gia.dsn)
        conn.autocommit = True                                     # mỗi câu hỏi là một giao dịch riêng, như Power BI
        cur = conn.cursor()
        while not dung.is_set():
            try:
                cur.execute("SELECT COUNT(*) FROM mart.dm_admission")
                so_lan.append(cur.fetchone()[0])
            except psycopg2.Error as e:
                loi.append(str(e))
        conn.close()

    luong = threading.Thread(target=doc)
    luong.start()
    try:
        kho_gia.xay()
        kho_gia.xay()
    finally:
        dung.set()
        luong.join()
    assert loi == [] and len(so_lan) > 10 and set(so_lan) == {27}


def test_nguoi_doc_do_giao_dich_dai_khong_lam_treo_viec_nap(kho_gia):
    """Một phiên mở giao dịch rồi bỏ đó vẫn giữ khoá trên bản cũ: bản mới vẫn được công bố, bản cũ xoá ở lần sau."""
    phien = psycopg2.connect(kho_gia.dsn)
    phien.cursor().execute("SELECT * FROM mart.dm_admission LIMIT 1")
    try:
        lan = kho_gia.xay()
        assert kho_gia.mot("SELECT trang_thai FROM meta.etl_run WHERE run_id = %s", lan) == "THÀNH CÔNG"
        assert len(schema_con_sot(kho_gia)) == 5
    finally:
        phien.close()
    kho_gia.xay()
    assert schema_con_sot(kho_gia) == []


def test_quyen_chi_doc_duoc_cap_lai_sau_moi_lan_nap(kho_gia):
    kho_gia.xay()
    assert kho_gia.mot("SELECT has_table_privilege('tro_ly_ai', 'mart.dm_admission', 'SELECT')")
    assert not kho_gia.mot("SELECT has_table_privilege('tro_ly_ai', 'mart.dm_admission', 'INSERT')")
    assert not kho_gia.mot("SELECT has_schema_privilege('tro_ly_ai', 'dw', 'USAGE')")


def test_moi_khoa_ngoai_deu_tra_duoc(kho_gia):
    """Thiếu danh mục thì rơi vào khoá 0, không mất dòng: tổng dòng mart = tổng dòng fact."""
    for mart, fact in (("dm_admission", "fact_admission"), ("dm_episode", "fact_episode"), ("dm_diagnosis", "fact_diagnosis"),
                       ("dm_icu_stay", "fact_icu_stay"), ("dm_bed_usage", "fact_transfer"), ("dm_lab", "fact_lab_result"),
                       ("dm_medication", "fact_prescription")):
        assert kho_gia.mot(f"SELECT COUNT(*) FROM mart.{mart}") == kho_gia.mot(f"SELECT COUNT(*) FROM dw.{fact}"), mart


def test_hai_lan_nap_khong_chay_chong_nhau(kho_gia):
    phien = psycopg2.connect(kho_gia.dsn)
    phien.cursor().execute("SELECT pg_advisory_lock(%s)", (KHOA_NAP,))
    try:
        with pytest.raises(RuntimeError, match="lần nạp khác"):
            kho_gia.xay()
    finally:
        phien.close()
