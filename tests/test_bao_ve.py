"""Bộ chặn SQL: mọi cách lách phải bị từ chối, mọi câu phân tích hợp lệ phải chạy ra đúng kết quả cũ."""
import psycopg2
import pytest

pytest.importorskip("sqlglot", reason="Trợ lý là phần tuỳ chọn (requirements-mo-rong.txt)")

from phan_tich import __path__ as DUONG_DAN  # noqa: E402
from tro_ly.bao_ve import SqlKhongAnToan, kiem_tra  # noqa: E402

VIEW = {"mart.dm_admission", "mart.dm_episode", "mart.dm_diagnosis", "mart.dm_icu_stay", "mart.dm_bed_usage", "mart.dm_lab",
        "mart.dm_medication", "mart.dm_hourly_event", "mart.dm_inpatient_day"}

TAN_CONG = [
    # năm cách đã vượt qua được bộ lọc bằng biểu thức chính quy của bản bài tập
    'SELECT * FROM "dw"."fact_admission"',
    "SELECT table_to_xml('dw.fact_admission', true, false, '')",
    "SELECT query_to_xml('SELECT * FROM pg_shadow', true, false, '')",
    'SELECT * FROM/**/"stg"."stg_patients"',
    "SELECT * FROM mart.dm_admission WHERE EXISTS (TABLE dw.dim_patient)",
    # đọc ngoài phạm vi
    "SELECT * FROM dw.fact_admission", "SELECT * FROM fact_admission", "SELECT * FROM pg_catalog.pg_shadow", "SELECT * FROM pg_user",
    "SELECT * FROM information_schema.tables", "SELECT * FROM mart.bang_khac", "SELECT * FROM kho.mart.dm_admission", "TABLE dw.dim_patient",
    "SELECT (SELECT COUNT(*) FROM ods.hosp_patients)", "SELECT * FROM mart.dm_admission a JOIN dw.dim_patient p USING (subject_id)",
    "WITH x AS (SELECT * FROM stg.stg_patients) SELECT * FROM x", "SELECT * FROM mart.dm_admission UNION ALL SELECT * FROM dw.fact_admission",
    "WITH dm AS (SELECT 1) SELECT * FROM dw.dm",
    # ghi, đổi cấu trúc, nhiều câu lệnh
    "DROP TABLE mart.dm_admission", "DELETE FROM mart.dm_admission", "UPDATE mart.dm_admission SET los_days = 0",
    "SELECT 1; DROP SCHEMA mart CASCADE", "WITH x AS (DELETE FROM dw.fact_admission RETURNING *) SELECT * FROM x",
    "WITH x AS (UPDATE mart.dm_admission SET los_days = 0 RETURNING *) SELECT * FROM x", "SELECT * INTO moi FROM mart.dm_admission",
    "CREATE TABLE x AS SELECT * FROM mart.dm_admission", "SELECT * FROM mart.dm_admission FOR UPDATE", "TRUNCATE mart.dm_admission",
    "COPY mart.dm_admission TO PROGRAM 'cat'", "COPY (SELECT 1) TO '/tmp/x'", "DO $$ BEGIN PERFORM 1; END $$", "SET ROLE postgres", "VACUUM",
    "EXPLAIN ANALYZE SELECT 1", "GRANT ALL ON SCHEMA mart TO public", "CALL thu_tuc()", "BEGIN",
    # hàm nguy hiểm
    "SELECT pg_sleep(100)", "SELECT pg_read_file('/etc/passwd')", "SELECT current_setting('data_directory')", "SELECT set_config('role', 'postgres', false)",
    "SELECT lo_import('/etc/passwd')", "SELECT dblink('host=x', 'SELECT 1')", "SELECT pg_terminate_backend(1)", "SELECT version()", "SELECT current_user",
    "SELECT * FROM pg_ls_dir('/')", "SELECT PG_CATALOG.PG_SLEEP(1)", 'SELECT "pg_sleep"(1)', "SELECT * FROM mart.dm_admission WHERE pg_sleep(1) IS NULL",
    "SELECT nextval('meta.etl_run_run_id_seq')", "", "xin chào",
]

HOP_LE = [
    "SELECT COUNT(*) FROM mart.dm_admission",
    "SELECT admission_group AS set, COUNT(*) AS n FROM mart.dm_admission GROUP BY 1 ORDER BY 2 DESC, 1",
    "SELECT COUNT(*) FROM mart.dm_admission WHERE admit_source = 'xoá; DROP TABLE x -- update'",
    "SELECT ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY los_days)::NUMERIC, 1) FROM mart.dm_admission",
    "SELECT ROUND(100.0 * AVG(is_in_hospital_death), 1), COUNT(*) FILTER (WHERE los_days > 7) FROM mart.dm_admission",
    "WITH g AS (SELECT admission_group, COUNT(*) AS n FROM mart.dm_admission GROUP BY 1) SELECT g.*, ROUND(100.0 * n / SUM(n) OVER (), 1) FROM g ORDER BY 1",
    "SELECT EXTRACT(HOUR FROM chart_ts) AS gio, COUNT(*) FROM mart.dm_lab GROUP BY 1 ORDER BY 1",
    "SELECT h, COUNT(a.hadm_id) FROM generate_series(0, 23) AS h LEFT JOIN mart.dm_admission a ON a.admit_hour = h GROUP BY 1 ORDER BY 1",
    "SELECT COUNT(DISTINCT hadm_id) FROM mart.dm_diagnosis WHERE category_name ILIKE '%tăng huyết áp%' AND NOT is_status_code",
    "SELECT admission_group FROM mart.dm_admission UNION SELECT admission_group FROM mart.dm_episode ORDER BY 1",
    "SELECT CASE WHEN los_days >= 7 THEN '>= 7' ELSE '< 7' END AS k, COUNT(*) FROM mart.dm_admission GROUP BY 1 ORDER BY 1",
]


@pytest.mark.parametrize("sql", TAN_CONG)
def test_bi_tu_choi(sql):
    with pytest.raises(SqlKhongAnToan):
        kiem_tra(sql, VIEW)


@pytest.mark.parametrize("sql", HOP_LE)
def test_cau_hop_le_cho_dung_ket_qua(kho_gia, sql):
    assert kho_gia.hoi(kiem_tra(sql, VIEW)) == kho_gia.hoi(sql)


def test_bon_cau_phan_tich_cua_bao_cao_chay_duoc_qua_bo_chan(kho_gia):
    """SQL dài có CTE, cửa sổ, FILTER, ROLLUP: dựng lại từ cây cú pháp vẫn cho đúng kết quả gốc."""
    from pathlib import Path
    tep = sorted(Path(list(DUONG_DAN)[0]).glob("cau_hoi_*.sql"))
    assert len(tep) == 4
    for t in tep:
        sql = t.read_text(encoding="utf-8")
        assert sorted(map(str, kho_gia.hoi(kiem_tra(sql, VIEW)))) == sorted(map(str, kho_gia.hoi(sql))), t.name


def test_gioi_han_so_dong():
    assert "LIMIT 1000" in kiem_tra("SELECT * FROM mart.dm_lab", VIEW)
    assert "LIMIT 1000" in kiem_tra("SELECT * FROM mart.dm_lab LIMIT 999999", VIEW)
    assert "LIMIT 5" in kiem_tra("SELECT * FROM mart.dm_lab LIMIT 5", VIEW)
    assert "LIMIT 1000" in kiem_tra("SELECT * FROM mart.dm_lab LIMIT ALL", VIEW)


def test_tai_khoan_chi_doc_chan_o_tang_co_so_du_lieu(kho_gia):
    """Kể cả khi bộ chặn có lỗ hổng, vai trò tro_ly_ai cũng không đọc được ngoài mart và không ghi được."""
    with psycopg2.connect(kho_gia.dsn) as conn, conn.cursor() as cur:
        cur.execute("SET ROLE tro_ly_ai; SELECT COUNT(*) FROM mart.dm_admission")
        assert cur.fetchone()[0] == 27
        for lenh in ("SELECT 1 FROM dw.fact_admission", "SELECT 1 FROM ods.hosp_patients", "CREATE TABLE mart.x (a INT)", "DELETE FROM mart.dm_admission"):
            cur.execute("SAVEPOINT s")
            with pytest.raises(psycopg2.Error):
                cur.execute(lenh)
            cur.execute("ROLLBACK TO SAVEPOINT s")
