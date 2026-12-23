"""Dòng lệnh:  python -m etl tai | xay | trang-thai | tu-dien | powerbi"""
import argparse
import sys
import time

from . import cau_hinh


def lenh_trang_thai(dsn):
    from .xay_kho import ket_noi
    with ket_noi(dsn) as conn, conn.cursor() as cur:
        cur.execute("SELECT run_id, started_at::TIMESTAMP(0), finished_at - started_at, trang_thai, thong_bao FROM meta.etl_run ORDER BY 1 DESC LIMIT 5")
        for r in cur.fetchall():
            print(f"Lần {r[0]:<4}{r[1]}  {str(r[2])[:10]:<12}{r[3]}  {r[4] or ''}")
        cur.execute("""SELECT muc, ma, so_vi_pham, mo_ta FROM meta.dq_result
                       WHERE run_id = (SELECT MAX(run_id) FROM meta.dq_result) ORDER BY 1, 2""")
        print()
        for muc, ma, n, mo_ta in cur.fetchall():
            print(f"{muc:<11}{ma:<22}{n:>8,}  {mo_ta}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m etl", description="Kho dữ liệu nội trú MIMIC-IV Demo")
    p.add_argument("lenh", choices=["tai", "xay", "trang-thai", "tu-dien", "powerbi"])
    lenh = p.parse_args().lenh
    if lenh == "tai":
        from .tai_du_lieu import tai
        tai()
    elif lenh == "tu-dien":
        from .tu_dien import ghi_markdown
        from .xay_kho import ket_noi
        with ket_noi(cau_hinh.dsn()) as conn, conn.cursor() as cur:
            print(f"Đã ghi {ghi_markdown(cur)}")
    elif lenh == "powerbi":
        from .xay_kho import ket_noi
        from .xuat_powerbi import xuat
        with ket_noi(cau_hinh.dsn()) as conn, conn.cursor() as cur:
            xuat(cur)
    elif lenh == "trang-thai":
        lenh_trang_thai(cau_hinh.dsn())
    else:
        from .xay_kho import KiemDinhThatBai, xay
        t0 = time.time()
        try:
            run_id = xay(cau_hinh.dsn(), cau_hinh.thu_muc_du_lieu())
        except KiemDinhThatBai as e:
            sys.exit(f"KHÔNG công bố bản mới, bản đang dùng giữ nguyên.\n{e}")
        print(f"Đã công bố bản mới (lần chạy {run_id}) sau {time.time() - t0:.1f} giây.")


if __name__ == "__main__":
    main()
