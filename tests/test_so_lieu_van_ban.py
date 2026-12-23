"""Con số viết trong README, báo cáo và tài liệu phải khớp ket_qua/chi_so.json (do notebook ghi ra)."""
import json

import pytest

from etl.cau_hinh import GOC
from phan_tich.bieu_do import so

C = json.loads((GOC / "ket_qua" / "chi_so.json").read_text(encoding="utf-8"))


def pt(ten, le=1):
    return f"{so(100 * C[ten]['gia_tri'], le)}%"


def khoang(ten, le=1, he_so=100, duoi="%"):
    thap, cao = C[ten]["ktc95"]
    return f"{so(he_so * thap, le)}–{so(he_so * cao, le)}{duoi}"


VAN_BAN = {
    "README.md": [
        pt("bien_co_30d"), khoang("bien_co_30d"), pt("lace10_so_ca", 0), pt("lace10_bao_phu", 0), pt("cc_pct_truoc_nhap", 0), khoang("cc_pct_truoc_nhap", 0),
        pt("cc_cho_giuong_4h", 0), pt("ngay_giuong_co_so", 0), so(C["ty_so_ngay_nam_can_bang"]["gia_tri"], 2), khoang("ty_so_ngay_nam_can_bang", 2, 1, ""),
        pt("xn_lap_ngoai_icu", 0), pt("xn_van_bt_ngoai_icu", 0), so(C["xn_bao_dong_ngoai_icu"]["n"], 0), so(C["mg_van_bt_ngoai_icu"]["n"], 0),
        pt("mg_van_bt_ngoai_icu", 0), pt("icu_giai_doan_truoc", 0), pt("icu_giai_doan_sau", 0), f"p = {so(C['icu_p_theo_luot']['gia_tri'], 3)}",
        f"p = {so(C['icu_p_theo_benh_nhan']['gia_tri'], 3)}"],
    "docs/THAM_DINH.md": [
        pt("tai_nhap_30d"), pt("tai_nhap_cach_cu"), pt("icu_giai_doan_truoc", 0), pt("icu_giai_doan_sau", 0), pt("nhap_ca_dem", 0), pt("den_ca_dem", 0),
        f"p = {so(C['icu_p_theo_luot']['gia_tri'], 3)}", f"p = {so(C['icu_p_theo_benh_nhan']['gia_tri'], 3)}"],
    "phan_tich/phan_tich_noi_tru.ipynb": [
        so(C["lace_auc"]["gia_tri"], 2), so(C["lace_oe"]["gia_tri"], 1), pt("top10_bn_tai_nhap", 0), pt("nhap_ca_dem", 0), pt("den_ca_dem", 0),
        pt("ngay_giuong_10pct_dai_nhat", 0), so(C["ty_so_ngay_nam_can_bang"]["gia_tri"], 1), pt("lay_mau_4_8h", 0), pt("xn_van_bt_khong_bu_ngoai_icu", 0),
        pt("mg_van_bt_ngoai_icu", 0), so(C["xn_bao_dong_ngoai_icu"]["n"], 0)],
}


@pytest.mark.parametrize("tep", VAN_BAN)
def test_con_so_trong_van_ban(tep):
    van_ban = (GOC / tep).read_text(encoding="utf-8")
    if tep.endswith(".ipynb"):
        van_ban = "\n".join("".join(o["source"]) for o in json.loads(van_ban)["cells"] if o["cell_type"] == "markdown")
    thieu = [s for s in VAN_BAN[tep] if s not in van_ban]
    assert thieu == [], f"{tep} không còn khớp kết quả phân tích"


def test_ban_tieng_anh_khop_ban_tieng_viet():
    anh = (GOC / "README.en.md").read_text(encoding="utf-8")
    for s in [pt("bien_co_30d"), khoang("bien_co_30d"), so(C["ty_so_ngay_nam_can_bang"]["gia_tri"], 2), so(C["mg_van_bt_ngoai_icu"]["n"], 0),
              so(C["icu_p_theo_luot"]["gia_tri"], 3), so(C["icu_p_theo_benh_nhan"]["gia_tri"], 3)]:
        assert s.replace(",", ".") in anh, s
