"""Dữ liệu xuất cho Power BI và các giá trị đúng ghi trong kiem_tra.dax, tính lại bằng pandas từ chính các tệp CSV đã xuất."""
import shutil

import pandas as pd
import psycopg2
import pytest

from dashboard.do_luong import BANG, DO_DO, QUAN_HE
from etl import xuat_powerbi


@pytest.fixture(scope="module")
def thu_muc_xuat(kho_that, tmp_path_factory):
    goc = tmp_path_factory.mktemp("powerbi")
    shutil.copytree(xuat_powerbi.GOC / "phan_tich", goc / "phan_tich", ignore=shutil.ignore_patterns("*.ipynb", "__pycache__"))
    cu, xuat_powerbi.GOC = xuat_powerbi.GOC, goc
    try:
        with psycopg2.connect(kho_that.dsn) as conn, conn.cursor() as cur:
            xuat_powerbi.xuat(cur, in_ra=lambda *_: None)
    finally:
        xuat_powerbi.GOC = cu
    return goc / "data" / "powerbi"


@pytest.fixture(scope="module")
def xuat(thu_muc_xuat):
    return {t: pd.read_csv(thu_muc_xuat / f"{t}.csv") for t in BANG}


def test_gia_tri_dung_cua_tung_do_do(xuat):
    e, a, x = xuat["fact_episode"], xuat["fact_admission"], xuat["xet_nghiem_lap_lai"]
    nt, ix, cc, noi = e[e.is_inpatient == 1], e[e.is_index == 1], a[a.is_ed_admission == 1], a[a.encounter_class == "INPATIENT"]
    bien_co = ix[(ix.is_readmit_30d == 1) | (ix.is_death_30d == 1)]
    tinh = {
        "Số đợt nằm viện": len(nt), "Tổng ngày nằm viện": nt.los_days.sum(), "Số ngày nằm trung vị": nt.los_days.median(), "Phần ngày nằm viện": 1,
        "Tỷ lệ tử vong trong viện": nt.is_in_hospital_death.mean(), "Số ca ra viện theo dõi được": len(ix), "Tỷ lệ tái nhập viện 30 ngày": ix.is_readmit_30d.mean(),
        "Số biến cố 30 ngày": len(bien_co), "Tỷ lệ biến cố 30 ngày": len(bien_co) / len(ix), "Ngưỡng đang chọn": 10,
        "Số ca phải theo dõi": (ix.lace_score >= 10).sum(), "Phần ca phải theo dõi": (ix.lace_score >= 10).mean(),
        "Phần biến cố bao được": (bien_co.lace_score >= 10).mean(),
        "Lượt làm thủ tục nhập viện qua Cấp cứu": len(cc), "Lượt đến Cấp cứu": (cc.ed_arrival_time_key >= 0).sum(),
        "Giờ trước nhập viện": noi.ed_wait_hours.mean(), "Giờ chờ giường": noi.ed_boarding_hours.mean(),
        "Phần thời gian trước nhập viện": noi.ed_wait_hours.mean() / (noi.ed_wait_hours.mean() + noi.ed_boarding_hours.mean()),
        "Số lần lặp lại": x.so_lap_lai.sum(), "Phần lặp lại": x.so_lap_lai.sum() / x.so_xn.sum(), "Lặp lại vẫn bình thường": x.lap_lai_van_bt.sum() / x.so_lap_lai.sum(),
    }
    assert set(tinh) == {m for _, m, _, _, _ in DO_DO}
    for _, ten, _, _, ghi_san in DO_DO:
        assert tinh[ten] == pytest.approx(ghi_san, abs=0.01 if ghi_san >= 2 else 0.0001), ten


def test_cau_kiem_tra_dax_dung_cu_phap_bang_hang(xuat, thu_muc_xuat):
    """DAX viết bảng nhiều cột bằng ngoặc tròn cho từng dòng. Dùng ngoặc nhọn thì Power BI báo không tìm thấy cột Value2."""
    dax = (thu_muc_xuat / "kiem_tra.dax").read_text(encoding="utf-8-sig")
    assert dax.count('        ( "') == len(DO_DO) and '{ "' not in dax


def test_quan_he_mot_nhieu_hop_le(xuat):
    for nhieu, mot, bat in QUAN_HE:
        (bn, cn), (bm, cm) = nhieu.split("."), mot.split(".")
        assert xuat[bm][cm].is_unique, mot
        thieu = set(xuat[bn][cn]) - set(xuat[bm][cm])
        assert thieu <= ({-1} if not bat else set()), (nhieu, thieu)          # -1 = lượt không qua Cấp cứu
