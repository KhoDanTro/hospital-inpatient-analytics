"""Xây kho theo kiểu "xây bản mới bên cạnh, kiểm định đạt mới hoán đổi".

    tệp .csv.gz ─► ods_moi ─► stg_moi ─► dw_moi ─► mart_moi ─► kiểm định ─► đổi tên schema (1 giao dịch)

Người dùng (Power BI, trợ lý AI) luôn đọc schema ods/ref/stg/dw/mart. Trong lúc xây, họ vẫn thấy bản cũ;
nếu bước nào lỗi hoặc có quy tắc CHẶN bị vi phạm thì bản mới bị xoá và bản cũ không hề thay đổi.
"""
import csv
import gzip
import re
import time
from pathlib import Path

import psycopg2
import psycopg2.errors
from psycopg2 import sql as pgsql
from psycopg2.extensions import make_dsn, parse_dsn

from .cau_hinh import REF_DIR, SQL_DIR, TEP_NGUON
from .tu_dien import cau_lenh_comment, chu_thich_mart

SCHEMAS = ("ods", "ref", "stg", "dw", "mart")
_TEN_SCHEMA = re.compile(r"\b(" + "|".join(SCHEMAS) + r")\.(?=[a-z_])")
BANG_REF = ("icd9_sang_icd10", "ten_nhom_icd10", "thuoc_atc", "charlson_lace", "lace_nguy_co")


class KiemDinhThatBai(Exception):
    """Có quy tắc mức CHẶN bị vi phạm: không công bố bản mới."""


def ket_noi(dsn):
    conn = psycopg2.connect(dsn)
    conn.set_client_encoding("UTF8")
    return conn


def tao_database_neu_chua_co(dsn):
    p = parse_dsn(dsn)
    db = p.get("dbname", "postgres")
    try:
        ket_noi(dsn).close()
        return
    except psycopg2.OperationalError as e:
        if "does not exist" not in str(e) and "không tồn tại" not in str(e):
            raise
    conn = psycopg2.connect(make_dsn(dsn, dbname="postgres"))
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(pgsql.SQL("CREATE DATABASE {} ENCODING 'UTF8' TEMPLATE template0").format(pgsql.Identifier(db)))
    conn.close()
    print(f"Đã tạo database {db}")


def doc_sql(ten_tep):
    """Đọc tệp SQL và trỏ mọi tên bảng sang schema *_moi. Tệp gốc vẫn viết dw.x, stg.x cho dễ đọc."""
    return _TEN_SCHEMA.sub(r"\1_moi.", (SQL_DIR / ten_tep).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------------------------- các bước xây
def nap_ods(cur, thu_muc: Path):
    """Nạp nguyên trạng từng tệp: mọi cột TEXT, đếm bản ghi trong tệp để đối soát."""
    cur.execute("CREATE TABLE ods_moi.load_log (bang TEXT PRIMARY KEY, tep TEXT, source_rows BIGINT, loaded_rows BIGINT)")
    for ten in TEP_NGUON:
        module, tep = ten.split("/")
        duong_dan = thu_muc / module / f"{tep}.csv.gz"
        if not duong_dan.exists():
            raise FileNotFoundError(f"Không thấy {duong_dan}. Chạy `python -m etl tai` hoặc sửa MIMIC_DIR trong .env.")
        bang = f"{module}_{tep}"
        with gzip.open(duong_dan, "rt", encoding="utf-8", newline="") as f:
            cot = [c.lower() for c in next(csv.reader(f))]
            f.seek(0)
            n_nguon = sum(1 for _ in csv.reader(f)) - 1
            f.seek(0)
            cur.execute(pgsql.SQL("CREATE TABLE ods_moi.{} ({})").format(
                pgsql.Identifier(bang), pgsql.SQL(", ").join(pgsql.SQL("{} TEXT").format(pgsql.Identifier(c)) for c in cot)))
            cur.copy_expert(f"COPY ods_moi.{bang} FROM STDIN WITH (FORMAT csv, HEADER true, NULL '')", f)
        cur.execute(f"SELECT COUNT(*) FROM ods_moi.{bang}")
        cur.execute("INSERT INTO ods_moi.load_log VALUES (%s, %s, %s, %s)", (bang, ten, n_nguon, cur.fetchone()[0]))


def nap_ref(cur):
    cur.execute(doc_sql("00_ref.sql"))
    for bang in BANG_REF:
        with open(REF_DIR / f"{bang}.csv", encoding="utf-8", newline="") as f:
            cur.copy_expert(f"COPY ref_moi.{bang} FROM STDIN WITH (FORMAT csv, HEADER true)", f)


def kiem_dinh(cur, run_id):
    """Chạy 05_kiem_dinh.sql, lưu kết quả vào meta.dq_result, trả về các quy tắc mức CHẶN bị vi phạm."""
    cur.execute(doc_sql("05_kiem_dinh.sql"))
    ket_qua = cur.fetchall()
    cur.executemany("INSERT INTO meta.dq_result (run_id, ma, muc, bang, mo_ta, so_vi_pham) VALUES (%s, %s, %s, %s, %s, %s)",
                    [(run_id, *r) for r in ket_qua])
    return [r for r in ket_qua if r[1] == "CHẶN" and r[4] > 0]


def cong_bo(conn):
    """Hoán đổi *_moi thành bản đang dùng. Đổi tên nằm trong MỘT giao dịch nên người đọc không thấy trạng thái dở dang."""
    with conn, conn.cursor() as cur:
        for s in SCHEMAS:
            cur.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", (s,))
            if cur.fetchone():
                cur.execute(f"ALTER SCHEMA {s} RENAME TO {s}_cu")
            cur.execute(f"ALTER SCHEMA {s}_moi RENAME TO {s}")
        # Quyền gắn với schema cũ, phải cấp lại: nếu quên, trợ lý AI báo "permission denied" sau mỗi lần nạp
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'tro_ly_ai'")
        if cur.fetchone():
            cur.execute("GRANT USAGE ON SCHEMA mart TO tro_ly_ai; GRANT SELECT ON ALL TABLES IN SCHEMA mart TO tro_ly_ai")


def xoa_schema(conn, hau_to, cho="5s"):
    """Xoá các schema *_moi hoặc *_cu. Nếu có người đang đọc dở thì chờ tối đa `cho` rồi trả về False, không treo."""
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SET LOCAL lock_timeout = %s", (cho,))
            for s in SCHEMAS:
                cur.execute(f"DROP SCHEMA IF EXISTS {s}{hau_to} CASCADE")
        return True
    except psycopg2.errors.LockNotAvailable:
        return False


META_DDL = """
CREATE SCHEMA IF NOT EXISTS meta;
CREATE TABLE IF NOT EXISTS meta.etl_run (
  run_id SERIAL PRIMARY KEY, started_at TIMESTAMP NOT NULL DEFAULT now(), finished_at TIMESTAMP,
  trang_thai TEXT NOT NULL DEFAULT 'ĐANG CHẠY', thong_bao TEXT);
CREATE TABLE IF NOT EXISTS meta.etl_step (
  run_id INT REFERENCES meta.etl_run, buoc TEXT, giay NUMERIC(8,2), PRIMARY KEY (run_id, buoc));
CREATE TABLE IF NOT EXISTS meta.dq_result (
  run_id INT REFERENCES meta.etl_run, ma TEXT, muc TEXT, bang TEXT, mo_ta TEXT, so_vi_pham BIGINT, PRIMARY KEY (run_id, ma));
"""


KHOA_NAP = 20261223          # khoá tư vấn của PostgreSQL: hai lần nạp chạy cùng lúc sẽ giẫm lên các schema *_moi


def cac_buoc(thu_muc):
    """(mã, tên, hàm nhận con trỏ). Dòng lệnh và Dagster cùng gọi danh sách này nên không có hai bản logic."""
    return [
        ("ods", "Nạp ODS", lambda c: nap_ods(c, Path(thu_muc))),
        ("ref", "Nạp bảng tham chiếu", nap_ref),
        ("stg", "Làm sạch (staging)", lambda c: c.execute(doc_sql("01_staging.sql"))),
        ("ddl", "Tạo lược đồ kho", lambda c: (c.execute(doc_sql("02_dw_ddl.sql")), c.execute(cau_lenh_comment(schema="dw_moi")))),
        ("dw", "Nạp kho", lambda c: c.execute(doc_sql("03_dw_load.sql"))),
        ("mart", "Tạo data mart", lambda c: (c.execute(doc_sql("04_data_marts.sql")), chu_thich_mart(c))),
    ]


def bat_dau(conn):
    """Ghi nhận lần nạp mới, dọn phần dở dang của lần trước, tạo các schema *_moi trống."""
    with conn, conn.cursor() as cur:
        cur.execute(META_DDL)
        cur.execute("UPDATE meta.etl_run SET trang_thai = 'THẤT BẠI', thong_bao = 'Bị ngắt giữa chừng', finished_at = now() WHERE finished_at IS NULL")
        cur.execute("INSERT INTO meta.etl_run DEFAULT VALUES RETURNING run_id")
        run_id = cur.fetchone()[0]
    if not (xoa_schema(conn, "_moi") and xoa_schema(conn, "_cu")):
        raise RuntimeError("Còn phiên đang đọc bản cũ. Đóng phiên đó rồi chạy lại.")
    with conn, conn.cursor() as cur:
        for s in SCHEMAS:
            cur.execute(f"CREATE SCHEMA {s}_moi")
    return run_id


def chay_buoc(conn, run_id, ten, ham):
    t0 = time.time()
    with conn, conn.cursor() as cur:
        ham(cur)
        giay = round(time.time() - t0, 2)
        cur.execute("INSERT INTO meta.etl_step VALUES (%s, %s, %s)", (run_id, ten, giay))
    return giay


def ket_thuc(conn, run_id, loi=None):
    """Công bố bản mới, hoặc huỷ nó và ghi lại lý do nếu có lỗi."""
    if loi is None:
        cong_bo(conn)
    else:
        conn.rollback()
        xoa_schema(conn, "_moi")
    with conn, conn.cursor() as cur:
        cur.execute("UPDATE meta.etl_run SET finished_at = now(), trang_thai = %s, thong_bao = %s WHERE run_id = %s",
                    ("THÀNH CÔNG" if loi is None else "THẤT BẠI", None if loi is None else f"{type(loi).__name__}: {loi}"[:1000], run_id))
    return xoa_schema(conn, "_cu")


def xay(dsn, thu_muc, in_ra=print):
    """Chạy toàn bộ. Trả về run_id khi thành công; khi lỗi thì dọn bản mới, giữ nguyên bản cũ rồi ném lại lỗi."""
    tao_database_neu_chua_co(dsn)
    conn = ket_noi(dsn)
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT pg_try_advisory_lock(%s)", (KHOA_NAP,))
            if not cur.fetchone()[0]:
                raise RuntimeError("Đang có một lần nạp khác chạy trên cùng database.")
        run_id = bat_dau(conn)
        try:
            for _, ten, ham in cac_buoc(thu_muc):
                in_ra(f"  {ten:<24}{chay_buoc(conn, run_id, ten, ham):6.1f} giây")
            with conn, conn.cursor() as cur:
                cur.execute("ANALYZE")
                chan = kiem_dinh(cur, run_id)
            if chan:
                raise KiemDinhThatBai("; ".join(f"{ma}: {n} vi phạm ({mo_ta})" for ma, _, _, mo_ta, n in chan))
        except Exception as e:
            ket_thuc(conn, run_id, loi=e)
            raise
        if not ket_thuc(conn, run_id):
            in_ra("  Đã công bố bản mới; bản cũ còn người đọc nên sẽ được xoá ở lần nạp sau.")
        return run_id
    finally:
        conn.close()
