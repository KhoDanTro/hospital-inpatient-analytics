"""Các hàm thống kê, so với giá trị đã biết hoặc với mô phỏng."""
import numpy as np
import pytest

from phan_tich.thong_ke import auc, bootstrap_theo_cum, hoan_vi_theo_cum, wilson


def test_wilson():
    assert wilson(10, 100) == pytest.approx((0.0552, 0.1744), abs=1e-4)      # so với statsmodels.proportion_confint
    assert wilson(0, 20)[0] == pytest.approx(0) and wilson(0, 20)[1] == pytest.approx(0.1611, abs=1e-4)


def test_auc():
    assert auc([0, 0, 1, 1], [1, 2, 3, 4]) == 1
    assert auc([0, 1, 0, 1], [5, 5, 5, 5]) == 0.5
    assert auc([0, 0, 1, 1], [1, 3, 2, 4]) == 0.75                           # 3 trong 4 cặp xếp đúng


def _luot(rng, so_bn=60, chech=0.0):
    """Mỗi bệnh nhân có nguy cơ riêng và 1–8 lượt: các lượt cùng bệnh nhân giống nhau."""
    so_luot = rng.integers(1, 9, so_bn)
    nhom = np.arange(so_bn) % 2 == 0
    nguy_co = np.clip(rng.beta(0.6, 0.9, so_bn) + chech * nhom, 0, 1)
    cum = np.repeat(np.arange(so_bn), so_luot)
    return cum, nhom[cum], (rng.random(len(cum)) < nguy_co[cum]).astype(float)


def test_hoan_vi_theo_cum_giu_dung_muc_y_nghia():
    """Không có khác biệt thật thì p < 0,05 chỉ nên xảy ra khoảng 5%. Kiểm định coi mọi lượt là độc lập báo nhầm nhiều hơn hẳn."""
    rng, theo_cum, theo_luot, n = np.random.default_rng(1), 0, 0, 300
    for i in range(n):
        cum, nhom, y = _luot(rng)
        theo_cum += hoan_vi_theo_cum(cum, nhom, y, n_lap=199, hat_giong=i)[1] < 0.05
        theo_luot += hoan_vi_theo_cum(np.arange(len(y)), nhom, y, n_lap=199, hat_giong=i)[1] < 0.05
    assert theo_cum / n < 0.09
    assert theo_luot / n > 2 * theo_cum / n


def test_hoan_vi_tu_choi_benh_nhan_o_hai_nhom():
    with pytest.raises(ValueError, match="hai nhóm"):
        hoan_vi_theo_cum([1, 1, 2], [True, False, True], [0, 1, 1])


def test_bootstrap_theo_cum_rong_hon_khi_cac_luot_phu_thuoc():
    cum, _, y = _luot(np.random.default_rng(3), so_bn=100)
    def tb(i):
        return y[i].mean()
    a, b = bootstrap_theo_cum(cum, tb, n_lap=2000)
    c, d = bootstrap_theo_cum(np.arange(len(y)), tb, n_lap=2000)
    assert (b - a) > 1.2 * (d - c) and a < y.mean() < b
