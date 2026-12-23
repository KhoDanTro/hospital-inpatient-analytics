"""Điều phối bằng Dagster: lịch chạy hằng đêm, cảm biến tệp mới, lịch sử và kiểm định trên giao diện web.

Tệp này KHÔNG chứa logic dữ liệu: mỗi asset chỉ gọi lại một bước trong etl/xay_kho.py, nên kết quả luôn giống `python -m etl xay`.
Chạy:  dagster dev -m dieu_phoi      rồi mở http://localhost:3000
"""
import json
import re
from contextlib import contextmanager

import dagster as dg

from etl import cau_hinh, xay_kho

NHOM = {"ods": "Tệp nguồn nạp nguyên trạng", "ref": "Bảng tham chiếu ICD, ATC, LACE", "stg": "Dữ liệu đã làm sạch và gắn cờ",
        "dw": "13 bảng chiều, 7 bảng sự kiện", "mart": "9 view cho báo cáo"}
QUY_TAC = re.findall(r"SELECT '([A-Z0-9_]+)'(?: AS ma)?, '(CHẶN|CẢNH BÁO|THÔNG TIN)'",
                     (cau_hinh.SQL_DIR / "05_kiem_dinh.sql").read_text(encoding="utf-8"))


@contextmanager
def phien():
    """Kết nối kèm mã của lần nạp đang chạy."""
    conn = xay_kho.ket_noi(cau_hinh.dsn())
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT MAX(run_id) FROM meta.etl_run")
            run_id = cur.fetchone()[0]
        yield conn, run_id
    finally:
        conn.close()


def _buoc(ma, truoc):
    """Một asset ứng với một tầng dữ liệu."""
    @dg.asset(name=ma, group_name="kho_noi_tru", description=NHOM[ma], deps=[truoc])
    def _chay():
        with phien() as (conn, run_id):
            buoc = [b for b in xay_kho.cac_buoc(cau_hinh.thu_muc_du_lieu()) if b[0] in {ma, "ddl" if ma == "dw" else ma}]
            return dg.MaterializeResult(metadata={"giay": sum(xay_kho.chay_buoc(conn, run_id, ten, ham) for _, ten, ham in buoc)})
    return _chay


@dg.asset(group_name="kho_noi_tru", description=NHOM["ods"], retry_policy=dg.RetryPolicy(max_retries=2, delay=30))
def ods():
    """Bước duy nhất được thử lại: đọc tệp có thể lỗi tạm thời, còn lỗi SQL thì chạy lại vẫn lỗi."""
    dsn = cau_hinh.dsn()
    xay_kho.tao_database_neu_chua_co(dsn)
    conn = xay_kho.ket_noi(dsn)
    try:
        run_id = xay_kho.bat_dau(conn)
        _, ten, ham = xay_kho.cac_buoc(cau_hinh.thu_muc_du_lieu())[0]
        return dg.MaterializeResult(metadata={"giay": xay_kho.chay_buoc(conn, run_id, ten, ham), "lan_nap": run_id})
    finally:
        conn.close()


ref, stg, dw, mart = _buoc("ref", "ods"), _buoc("stg", "ref"), _buoc("dw", "stg"), _buoc("mart", "dw")


@dg.multi_asset_check(name="kiem_dinh", specs=[dg.AssetCheckSpec(ma, asset="mart", blocking=muc == "CHẶN") for ma, muc in QUY_TAC])
def kiem_dinh():
    """Chạy đúng tệp sql/05_kiem_dinh.sql. Quy tắc mức CHẶN mà bị vi phạm thì ban_dang_dung không chạy, bản cũ được giữ."""
    with phien() as (conn, run_id), conn, conn.cursor() as cur:
        xay_kho.kiem_dinh(cur, run_id)
        cur.execute("SELECT ma, muc, mo_ta, so_vi_pham FROM meta.dq_result WHERE run_id = %s", (run_id,))
        ket_qua = cur.fetchall()
    for ma, muc, mo_ta, n in ket_qua:
        yield dg.AssetCheckResult(check_name=ma, asset_key="mart", passed=n == 0 or muc == "THÔNG TIN", description=mo_ta, metadata={"so_ban_ghi": n},
                                  severity=dg.AssetCheckSeverity.ERROR if muc == "CHẶN" else dg.AssetCheckSeverity.WARN)


@dg.asset(group_name="kho_noi_tru", deps=["mart"], description="Hoán đổi bản mới thành bản đang dùng trong một giao dịch")
def ban_dang_dung():
    with phien() as (conn, run_id):
        xay_kho.ket_thuc(conn, run_id)
        return dg.MaterializeResult(metadata={"lan_nap": run_id})


nap_kho = dg.define_asset_job("nap_kho", selection=dg.AssetSelection.all(), description="Nạp lại toàn bộ, kiểm định rồi công bố")


@dg.sensor(job=nap_kho, minimum_interval_seconds=60, description="Có tệp nguồn mới hoặc vừa đổi thì nạp lại")
def tep_nguon_thay_doi(context):
    goc = cau_hinh.thu_muc_du_lieu()
    nay = {t: (goc / f"{t}.csv.gz").stat().st_mtime for t in cau_hinh.TEP_NGUON if (goc / f"{t}.csv.gz").exists()}
    truoc = json.loads(context.cursor) if context.cursor else None
    context.update_cursor(json.dumps(nay))
    if truoc is None or nay == truoc:
        return dg.SkipReason("Tệp nguồn không đổi.")
    return dg.RunRequest(run_key=str(max(nay.values())))


defs = dg.Definitions(
    assets=[ods, ref, stg, dw, mart, ban_dang_dung],
    asset_checks=[kiem_dinh],
    jobs=[nap_kho],
    schedules=[dg.ScheduleDefinition(name="hang_dem_2h", job=nap_kho, cron_schedule="0 2 * * *", execution_timezone="Asia/Ho_Chi_Minh")],
    sensors=[tep_nguon_thay_doi],
    executor=dg.in_process_executor,       # các bước nối tiếp nhau và chỉ gửi SQL: mở tiến trình riêng cho từng bước chỉ tốn thêm thời gian
)
