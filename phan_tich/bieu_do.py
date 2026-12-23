"""Kiểu biểu đồ dùng chung: nền trắng, một màu nhấn, chữ đặt sát dữ liệu thay cho chú giải."""
from decimal import ROUND_HALF_UP, Decimal

import matplotlib.pyplot as plt

XANH, XANH_NHAT, CAM, XAM, CHU, LUOI = "#1f5f99", "#a3bdd6", "#c8641b", "#a9b1ba", "#2b2f33", "#e3e6e9"


def dat_kieu():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10, "figure.dpi": 110, "savefig.dpi": 160, "savefig.bbox": "tight",
        "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": XAM, "axes.labelcolor": CHU,
        "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 10,
        "text.color": CHU, "xtick.color": CHU, "ytick.color": CHU, "axes.grid": False, "grid.color": LUOI, "grid.linewidth": 0.8,
        "axes.axisbelow": True, "legend.frameon": False,
    })


def so(x, le=1):
    """Số theo lối viết tiếng Việt: 19.3 -> '19,3'; 11177 -> '11.177'. Làm tròn 0,5 lên như SQL, không theo kiểu mặc định của Python."""
    tron = Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-le), rounding=ROUND_HALF_UP)
    return f"{tron:,}".replace(",", "_").replace(".", ",").replace("_", ".")
