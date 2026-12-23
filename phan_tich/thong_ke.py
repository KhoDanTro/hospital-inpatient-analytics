"""Các phép thống kê dùng trong báo cáo, viết gọn trên numpy để đọc được từng bước.

Điểm chung: một bệnh nhân có thể nằm viện nhiều lần (ở đây nhiều nhất 20 lượt), nên các lượt KHÔNG độc lập với nhau.
Mọi khoảng tin cậy và kiểm định vì thế lấy lại mẫu theo BỆNH NHÂN, không theo lượt.
"""
import numpy as np

Z95 = 1.959964


def wilson(so_ca, tong, z=Z95):
    """Khoảng tin cậy Wilson 95% cho một tỷ lệ. Dùng khi các quan sát độc lập; không bao giờ vượt ra ngoài [0, 1]."""
    if tong == 0:
        return (np.nan, np.nan)
    p, m = so_ca / tong, 1 + z ** 2 / tong
    giua = (p + z ** 2 / (2 * tong)) / m
    ban_kinh = z * np.sqrt(p * (1 - p) / tong + z ** 2 / (4 * tong ** 2)) / m
    return (giua - ban_kinh, giua + ban_kinh)


def bootstrap_theo_cum(cum, ham, n_lap=5000, hat_giong=2026):
    """Khoảng tin cậy 95% bằng cách rút lại CẢ CỤM (bệnh nhân) có hoàn lại.

    cum : mảng mã bệnh nhân của từng dòng
    ham : hàm nhận mảng chỉ số dòng được chọn, trả về một con số
    """
    rng = np.random.default_rng(hat_giong)
    ma, vi_tri = np.unique(np.asarray(cum), return_inverse=True)
    thu_tu = np.argsort(vi_tri, kind="stable")
    dong_cua = np.split(thu_tu, np.cumsum(np.bincount(vi_tri))[:-1])      # các dòng thuộc từng bệnh nhân
    gia_tri = []
    for _ in range(n_lap):
        chon = rng.integers(0, len(ma), len(ma))
        v = ham(np.concatenate([dong_cua[i] for i in chon]))
        if np.isfinite(v):
            gia_tri.append(v)
    return tuple(np.percentile(gia_tri, [2.5, 97.5]))


def hoan_vi_theo_cum(cum, nhom, gia_tri, n_lap=10000, hat_giong=2026):
    """Giá trị p hai phía cho hiệu trung bình giữa hai nhóm, xáo nhãn nhóm ở mức bệnh nhân.

    Mỗi bệnh nhân phải thuộc đúng một nhóm (ví dụ giai đoạn 2011–2013 hoặc 2014–2016).
    """
    rng = np.random.default_rng(hat_giong)
    ma, dau, vi_tri = np.unique(np.asarray(cum), return_index=True, return_inverse=True)
    nhom, gia_tri = np.asarray(nhom, dtype=bool), np.asarray(gia_tri, dtype=float)
    nhom_bn = nhom[dau]
    if not np.array_equal(nhom_bn[vi_tri], nhom):
        raise ValueError("Có bệnh nhân nằm ở cả hai nhóm")
    tong, dem = np.bincount(vi_tri, gia_tri), np.bincount(vi_tri)

    def hieu(g):
        return tong[g].sum() / dem[g].sum() - tong[~g].sum() / dem[~g].sum()

    quan_sat = hieu(nhom_bn)
    gia = np.array([hieu(rng.permutation(nhom_bn)) for _ in range(n_lap)])
    return quan_sat, (1 + np.sum(np.abs(gia) >= abs(quan_sat) - 1e-12)) / (n_lap + 1)


def auc(bien_co, diem):
    """Diện tích dưới đường ROC = xác suất một ca có biến cố được chấm điểm cao hơn một ca không có (hoà tính 1/2)."""
    y, d = np.asarray(bien_co, dtype=bool), np.asarray(diem, dtype=float)
    co, khong = d[y], np.sort(d[~y])
    if len(co) == 0 or len(khong) == 0:
        return np.nan
    thang = np.searchsorted(khong, co, side="left")
    hoa = np.searchsorted(khong, co, side="right") - thang
    return (thang + 0.5 * hoa).sum() / (len(co) * len(khong))
