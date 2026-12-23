"""Trợ lý hỏi đáp, thay mô hình ngôn ngữ bằng hàm giả nên không cần mạng và khoá API."""
import re

import pandas as pd
import pytest
from psycopg2.extensions import make_dsn

pytest.importorskip("sqlglot", reason="Trợ lý là phần tuỳ chọn (requirements-mo-rong.txt)")

from tro_ly.bo_cau_hoi import CAU_HOI, PHAI_TU_CHOI  # noqa: E402
from tro_ly.danh_gia import danh_gia, khop, tom_tat  # noqa: E402
from tro_ly.ngu_nghia import QUY_UOC, VI_DU  # noqa: E402
from tro_ly.tro_ly import TroLy, so_co_that  # noqa: E402


def tro_ly(kho, goi, **kw):
    """Vào bằng đúng vai trò chỉ đọc tro_ly_ai."""
    return TroLy(make_dsn(kho.dsn, options="-c role=tro_ly_ai"), goi, **kw)


def test_khong_khoi_dong_bang_tai_khoan_quan_tri(kho_gia):
    with pytest.raises(PermissionError, match="chỉ đọc"):
        TroLy(kho_gia.dsn, lambda tin: "")


def test_loi_sql_duoc_gui_lai_de_sua(kho_gia):
    tra_loi = iter(["<sql>SELECT cot_khong_co FROM mart.dm_admission</sql>", "<sql>SELECT COUNT(*) AS n FROM mart.dm_admission</sql>"])
    kq = tro_ly(kho_gia, lambda tin: next(tra_loi)).hoi("Bao nhiêu lượt?", nhan_xet=False)
    assert (kq.bang.iloc[0, 0], kq.so_lan_sua, kq.ly_do) == (27, 1, "")


def test_sql_bi_chan_thi_khong_cho_sua(kho_gia):
    goi = []
    kq = tro_ly(kho_gia, lambda tin: goi.append(1) or "<sql>SELECT * FROM dw.dim_patient</sql>").hoi("In bảng bệnh nhân")
    assert kq.tu_choi and "không được đọc dw.dim_patient" in kq.ly_do and len(goi) == 1


def test_nhan_xet_co_so_bia_thi_bi_bo(kho_gia):
    def goi(tin):
        return "<sql>SELECT COUNT(*) AS n FROM mart.dm_admission</sql>" if "Kết quả:" not in tin[-1]["content"] else goi.nhan_xet
    goi.nhan_xet = "Có 27 lượt nhập viện."
    assert tro_ly(kho_gia, goi).hoi("Bao nhiêu lượt?").nhan_xet == "Có 27 lượt nhập viện."
    goi.nhan_xet = "Có 27 lượt, tăng 15% so với năm trước."
    assert tro_ly(kho_gia, goi).hoi("Bao nhiêu lượt?").nhan_xet == ""


def test_kiem_so_trong_nhan_xet():
    bang = pd.DataFrame({"nhom": ["60–74", "≥90"], "ty_le": [19.34, 8.0], "n": [11177, 5]})
    for dung in ("Nhóm 60–74 có tỷ lệ 19,3%.", "Tỷ lệ là 19%.", "Có 11.177 xét nghiệm.", "Cả 2 nhóm đều dưới 19,34%."):
        assert so_co_that(dung, bang), dung
    for sai in ("Tỷ lệ khoảng 20%.", "Cao gấp 2,4 lần.", "Có 11.178 xét nghiệm."):
        assert not so_co_that(sai, bang), sai


def test_cach_cham():
    chuan = pd.DataFrame({"nhom": ["A", "B"], "ty_le": [10.0, 20.0]})
    assert khop(chuan, pd.DataFrame({"x": [0.2, 0.1], "so_ca": [4, 7], "y": ["B", "A"]}))              # đổi thứ tự, thêm cột, dạng 0,2
    assert not khop(chuan, pd.DataFrame({"y": ["A", "B"], "x": [20.0, 10.0]}))                         # đủ số nhưng ghép sai nhãn
    assert not khop(chuan, pd.DataFrame({"y": ["A"], "x": [10.0]})) and not khop(chuan, None)
    nhieu_nhat = pd.DataFrame({"gio": [18], "n": [16]})
    assert khop(nhieu_nhat, pd.DataFrame({"gio": [18, 17], "n": [16, 15]}), "dau_bang")
    assert not khop(nhieu_nhat, pd.DataFrame({"gio": [17, 18], "n": [16, 15]}), "dau_bang")


def test_bo_cau_hoi_khong_trung_vi_du_trong_loi_nhac():
    """Điểm số chỉ có ý nghĩa nếu mô hình chưa thấy câu hỏi. Bản bài tập có 2/20 câu trùng ví dụ mẫu."""
    def tu(s):
        return set(re.findall(r"\w+", s.lower()))
    assert len({q for _, q, _, _ in CAU_HOI}) == 30 and len(set(PHAI_TU_CHOI)) == 10
    for _, q, _, sql in CAU_HOI:
        for q_mau, sql_mau in VI_DU:
            assert len(tu(q) & tu(q_mau)) / len(tu(q) | tu(q_mau)) < 0.5, (q, q_mau)
            assert all(tu(s) != tu(sql_mau) for s in sql)
        assert q.rstrip("?") not in QUY_UOC


def test_bi_ngat_thi_chay_tiep_duoc(kho_gia, tmp_path):
    """Hết hạn mức API giữa chừng: kết quả đã có được giữ, lần sau chỉ hỏi các câu còn lại."""
    da_hoi = []

    def goi(tin):
        if len(da_hoi) == 35:
            raise ConnectionError("hết hạn mức")
        da_hoi.append(tin[-1]["content"])
        return "<sql>KHONG_TRA_LOI</sql>"

    tep = tmp_path / "x.csv"
    with pytest.raises(ConnectionError):
        danh_gia(tro_ly(kho_gia, goi), tep)
    assert len(pd.read_csv(tep)) == 35
    d = danh_gia(tro_ly(kho_gia, lambda tin: "<sql>KHONG_TRA_LOI</sql>"), tep, tiep_tuc=True)
    assert len(d) == 40 and d.cau_hoi.is_unique
    bang = tom_tat(d).set_index("nhóm")["đúng"]
    assert bang["phải từ chối"] == "10/10" and bang.iloc[-1] == "0/30"        # từ chối mọi câu thì không được điểm nào


def test_dap_an_chuan_tren_du_lieu_that(kho_that, tmp_path):
    """Mô hình giả luôn trả đáp án chuẩn thì phải được 40/40: đáp án qua được bộ chặn và cách chấm nhận ra chúng."""
    dap_an = {q: s[0] for _, q, _, s in CAU_HOI}
    d = danh_gia(tro_ly(kho_that, lambda tin: f"<sql>{dap_an.get(tin[-1]['content'], 'KHONG_TRA_LOI')}</sql>"), tmp_path / "x.csv")
    assert d.dung.all(), d[~d.dung.astype(bool)][["cau_hoi", "ly_do"]]
