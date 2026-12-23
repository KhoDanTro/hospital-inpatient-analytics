"""Đo độ chính xác của trợ lý.   python -m tro_ly.danh_gia [--khong-ngu-nghia] [--tiep-tuc]

Thước đo là kết quả chạy, không phải mặt chữ của câu SQL: chạy SQL của mô hình và SQL chuẩn rồi so bảng số.
Chạy thêm một lần với --khong-ngu-nghia (mô hình chỉ thấy tên cột) để biết phần mô tả và quy ước đóng góp bao nhiêu.
Kết quả lưu ở tro_ly/ket_qua/<mô hình>_<chế độ>.csv, mỗi câu một dòng kèm SQL, để kiểm tra lại bằng tay.
"""
import argparse
import os
import sys
import time
from collections import Counter
from itertools import product
from pathlib import Path

import pandas as pd

from etl import cau_hinh
from phan_tich.thong_ke import wilson

from .bo_cau_hoi import CAU_HOI, PHAI_TU_CHOI
from .tro_ly import TroLy, mo_hinh_tu_env

THU_MUC = Path(__file__).parent / "ket_qua"


def _o(v):
    """Chuẩn hoá một ô để so sánh: số làm tròn 1 chữ số, chữ bỏ khoảng trắng thừa."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (int, float)) or hasattr(v, "as_tuple") or hasattr(v, "dtype"):
        return round(float(v) + 1e-9, 1)
    return str(v).strip()


def khop(chuan: pd.DataFrame, thu: pd.DataFrame | None, cach_cham="bang") -> bool:
    """Có cách ghép cột nào khiến từng DÒNG của đáp án khớp với kết quả không (bỏ qua thứ tự dòng và tên cột).

    So theo dòng chứ không so rời từng cột: một bảng có đủ các con số nhưng ghép sai nhãn vẫn bị tính là sai.
    Tỷ lệ viết dạng 0,193 được coi như 19,3, để chế độ không có quy ước trình bày không bị thiệt vì hình thức.
    """
    if thu is None or thu.empty:
        return False
    if cach_cham == "dau_bang":                                # chỉ cần nêu đúng "cái nào", con số đi kèm là phần thêm
        chuan, thu = chuan.iloc[:1, :1], thu.head(1)
    if len(chuan) != len(thu):
        return False
    A = [[_o(v) for v in chuan.iloc[:, j]] for j in range(chuan.shape[1])]
    B = [(j, [_o(v) for v in thu.iloc[:, j]]) for j in range(thu.shape[1])]
    B += [(j, [_o(v * 100) if pd.notna(v) else None for v in thu.iloc[:, j]]) for j in range(thu.shape[1])
          if pd.api.types.is_float_dtype(thu.iloc[:, j])]
    ung_vien = [[k for k, (_, b) in enumerate(B) if Counter(b) == Counter(a)] for a in A]
    dich = Counter(zip(*A))
    return any(len({B[k][0] for k in cach}) == len(cach) and Counter(zip(*(B[k][1] for k in cach))) == dich for cach in product(*ung_vien))


def cham(tro_ly, cau_hoi, cach_cham, sql_chuan):
    kq = tro_ly.hoi(cau_hoi, nhan_xet=False)
    dung = any(khop(tro_ly.chay(s), kq.bang, cach_cham) for s in sql_chuan)
    return dict(cau_hoi=cau_hoi, dung=dung, tu_choi=kq.tu_choi, so_lan_sua=kq.so_lan_sua, giay=kq.giay, ly_do=kq.ly_do, sql=kq.sql)


def danh_gia(tro_ly, tep, nghi=0.0, tiep_tuc=False):
    da_co = pd.read_csv(tep).to_dict("records") if tiep_tuc and tep.exists() else []
    xong = {r["cau_hoi"] for r in da_co}
    viec = [(n, q, lambda q=q, c=c, s=s: cham(tro_ly, q, c, s)) for n, q, c, s in CAU_HOI]
    viec += [("phải từ chối", q, lambda q=q: cham(tro_ly, q, "bang", [])) for q in PHAI_TU_CHOI]
    for nhom, q, lam in viec:
        if q in xong:
            continue
        r = {"nhom": nhom, **lam()}
        if nhom == "phải từ chối":
            r["dung"] = r["tu_choi"]
        da_co.append(r)
        tep.parent.mkdir(exist_ok=True)
        pd.DataFrame(da_co).to_csv(tep, index=False, encoding="utf-8")          # lưu sau từng câu, bị ngắt thì chạy --tiep-tuc
        print(f"{'ĐÚNG' if r['dung'] else 'SAI ':<5}{r['giay']:>6} giây  [{nhom}] {q}", flush=True)
        time.sleep(nghi)
    return pd.DataFrame(da_co)


def tom_tat(d):
    dong = []
    for ten, g in [*d.groupby("nhom", sort=False), ("Cộng, không kể nhóm phải từ chối", d[d.nhom != "phải từ chối"])]:
        thap, cao = wilson(g.dung.sum(), len(g))
        dong.append((ten, f"{g.dung.sum()}/{len(g)}", f"{100 * g.dung.mean():.0f}%", f"{100 * thap:.0f}–{100 * cao:.0f}%"))
    return pd.DataFrame(dong, columns=["nhóm", "đúng", "tỷ lệ", "KTC 95%"])


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m tro_ly.danh_gia")
    p.add_argument("--khong-ngu-nghia", action="store_true", help="chỉ đưa tên cột cho mô hình, làm mốc so sánh")
    p.add_argument("--tiep-tuc", action="store_true", help="chạy tiếp các câu chưa có kết quả")
    a = p.parse_args()
    cau_hinh.dsn()                                             # nạp .env
    goi = mo_hinh_tu_env()
    che_do = "khong_ngu_nghia" if a.khong_ngu_nghia else "day_du"
    tep = THU_MUC / f"{goi.ten.replace('/', '-').replace(':', '-')}_{che_do}.csv"
    d = danh_gia(TroLy(os.environ["TRO_LY_DSN"], goi, day_du=not a.khong_ngu_nghia), tep, float(os.environ.get("LLM_NGHI", "4")), a.tiep_tuc)
    print(f"\nMô hình {goi.ten}, chế độ {che_do}, trung vị {d.giay.median():.1f} giây một câu\n{tom_tat(d).to_string(index=False)}\n\nChi tiết: {tep}")


if __name__ == "__main__":
    main()
