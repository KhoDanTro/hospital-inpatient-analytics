"""Chuẩn bị hai kho để kiểm thử, đều nằm ở database riêng (tiền tố kiemthu_), không đụng vào kho đang dùng.

  kho_gia  : dữ liệu giả, luôn chạy được
  kho_that : MIMIC-IV Demo, tự bỏ qua nếu chưa tải dữ liệu
"""
import sys
from pathlib import Path

import pandas as pd
import psycopg2
import pytest
from psycopg2.extensions import make_dsn

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]

import du_lieu_gia  # noqa: E402
from etl import cau_hinh, xay_kho  # noqa: E402


class Kho:
    def __init__(self, dsn, thu_muc):
        self.dsn, self.thu_muc = dsn, Path(thu_muc)

    def xay(self, thu_muc=None):
        return xay_kho.xay(self.dsn, thu_muc or self.thu_muc, in_ra=lambda *_: None)

    def hoi(self, sql, *tham_so):
        with psycopg2.connect(self.dsn) as conn, conn.cursor() as cur:
            cur.execute(sql, tham_so or None)
            return cur.fetchall()

    def mot(self, sql, *tham_so):
        return self.hoi(sql, *tham_so)[0][0]

    def bang(self, sql):
        with psycopg2.connect(self.dsn) as conn, conn.cursor() as cur:
            cur.execute(sql)
            return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


def _tao_kho(ten, thu_muc):
    goc = cau_hinh.dsn()
    try:
        conn = psycopg2.connect(make_dsn(goc, dbname="postgres"))
    except psycopg2.OperationalError as e:
        pytest.skip(f"Không kết nối được PostgreSQL: {e}")
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS kiemthu_{ten} WITH (FORCE)")
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'tro_ly_ai'")
        if not cur.fetchone():
            cur.execute("CREATE ROLE tro_ly_ai NOLOGIN")
    conn.close()
    kho = Kho(make_dsn(goc, dbname=f"kiemthu_{ten}"), thu_muc)
    kho.xay()
    return kho


@pytest.fixture(scope="session")
def kho_gia(tmp_path_factory):
    return _tao_kho("gia", du_lieu_gia.ghi(du_lieu_gia.tao_bang(), tmp_path_factory.mktemp("mimic_gia")))


@pytest.fixture(scope="session")
def kho_that():
    thu_muc = cau_hinh.thu_muc_du_lieu()
    if not (thu_muc / "hosp" / "admissions.csv.gz").exists():
        pytest.skip("Chưa có dữ liệu MIMIC-IV Demo (chạy `python -m etl tai`)")
    return _tao_kho("that", thu_muc)
