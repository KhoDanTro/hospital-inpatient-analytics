"""Tải 12 tệp cần dùng của MIMIC-IV Clinical Database Demo 2.2 từ PhysioNet và kiểm mã SHA-256."""
import hashlib
import urllib.error
import urllib.request

from .cau_hinh import GOC, TEP_NGUON, thu_muc_du_lieu

NGUON = "https://physionet.org/files/mimic-iv-demo/2.2/"


def ma_chuan():
    """Mã SHA-256 do PhysioNet công bố, lưu kèm kho mã."""
    ra = {}
    for dong in (GOC / "data" / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        ma, _, ten = dong.partition(" ")
        ra[ten.strip()] = ma
    return ra


def _sha256(tep):
    h = hashlib.sha256()
    with open(tep, "rb") as f:
        for khoi in iter(lambda: f.read(1 << 20), b""):
            h.update(khoi)
    return h.hexdigest()


def tai(in_ra=print):
    goc, ma = thu_muc_du_lieu(), ma_chuan()
    for ten in [f"{t}.csv.gz" for t in TEP_NGUON] + ["LICENSE.txt", "README.txt"]:
        dich = goc / ten
        if not (dich.exists() and _sha256(dich) == ma[ten]):
            dich.parent.mkdir(parents=True, exist_ok=True)
            try:
                with urllib.request.urlopen(NGUON + ten, timeout=120) as r:
                    dich.write_bytes(r.read())
            except urllib.error.URLError as e:
                raise SystemExit(f"Không tải được {ten} ({e}). Tải bộ dữ liệu bằng tay từ https://doi.org/10.13026/dp1f-ex47 "
                                 "rồi ghi đường dẫn thư mục chứa hosp và icu vào MIMIC_DIR trong .env.") from None
            if _sha256(dich) != ma[ten]:
                dich.unlink()
                raise SystemExit(f"Mã SHA-256 của {ten} không khớp, đã xoá tệp vừa tải.")
        in_ra(f"  {ten:<34} khớp SHA-256")
    in_ra(f"Dữ liệu nằm ở {goc}")
