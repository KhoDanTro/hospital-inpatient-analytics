"""Kiểm tra câu SQL do mô hình ngôn ngữ viết ra trước khi chạy.

Bản bài tập dùng biểu thức chính quy và danh sách từ cấm, bị vượt qua bằng tên đặt trong dấu nháy kép, bằng chú thích chèn giữa
hai từ và bằng các hàm như query_to_xml. Bản này làm ngược lại:
  1. Phân tích câu SQL thành cây cú pháp (sqlglot), chỉ nhận đúng MỘT câu truy vấn.
  2. Chỉ cho phép những gì có trong danh sách: view của schema mart, và các hàm thống kê, toán, chuỗi, thời gian thông dụng.
  3. Chạy câu SQL DỰNG LẠI TỪ CÂY đã kiểm, không chạy chuỗi gốc, nên không có gì lọt qua bằng cách viết lắt léo.
Lớp bảo vệ quyết định vẫn là tài khoản chỉ đọc trong PostgreSQL (tao_tai_khoan.sql); phần này chặn sớm và báo lý do dễ hiểu.
"""
import sqlglot
from sqlglot import exp

SO_DONG_TOI_DA = 1000
HAM_CHO_PHEP = {
    # gộp và cửa sổ
    "COUNT", "COUNT_IF", "SUM", "AVG", "MIN", "MAX", "PERCENTILE_CONT", "PERCENTILE_DISC", "QUANTILE", "STDDEV", "STDDEV_SAMP", "STDDEV_POP",
    "VARIANCE", "VAR_SAMP", "VAR_POP", "CORR", "ROW_NUMBER", "RANK", "DENSE_RANK", "NTILE", "LAG", "LEAD", "FIRST_VALUE", "LAST_VALUE", "PERCENT_RANK",
    "CUME_DIST", "STRING_AGG", "GROUP_CONCAT", "ARRAY_AGG", "BOOL_OR", "BOOL_AND", "LOGICAL_OR", "LOGICAL_AND", "MODE",
    # toán và logic
    "ROUND", "ABS", "CEIL", "CEILING", "FLOOR", "POWER", "POW", "SQRT", "LN", "LOG", "EXP", "MOD", "SIGN", "TRUNC", "GREATEST", "LEAST", "COALESCE", "NULLIF",
    "CAST", "TRY_CAST", "CASE", "IF", "AND", "OR", "NOT", "XOR", "ANY", "EXISTS", "WIDTH_BUCKET", "GROUPING",
    # chuỗi và thời gian
    "LOWER", "UPPER", "TRIM", "LTRIM", "RTRIM", "SUBSTRING", "LEFT", "RIGHT", "LENGTH", "REPLACE", "CONCAT", "CONCAT_WS", "SPLIT_PART", "INITCAP", "LPAD", "RPAD",
    "POSITION", "STR_POSITION", "STRPOS", "REGEXP_LIKE", "REGEXP_I_LIKE", "EXTRACT", "DATE_PART", "DATE_TRUNC", "TIMESTAMP_TRUNC", "TO_CHAR", "TIME_TO_STR", "INTERVAL", "GENERATE_SERIES",
    "EXPLODING_GENERATE_SERIES", "UNNEST", "EXPLODE", "ARRAY",
}
CAU_LENH_CAM = (exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Alter, exp.Command, exp.Into, exp.Lock, exp.Copy, exp.Set,
                exp.Transaction, exp.Commit, exp.Rollback, exp.TruncateTable, exp.Grant)


class SqlKhongAnToan(ValueError):
    """Câu SQL bị từ chối, kèm lý do bằng tiếng Việt."""


def _ten_ham(nut):
    return (nut.name if isinstance(nut, exp.Anonymous) else nut.sql_name()).upper()


def kiem_tra(sql, view_cho_phep, so_dong=SO_DONG_TOI_DA):
    """Trả về câu SQL an toàn để chạy (đã giới hạn số dòng), hoặc ném SqlKhongAnToan."""
    try:
        cau = [c for c in sqlglot.parse(sql, read="postgres") if c is not None]
    except sqlglot.errors.SqlglotError as e:
        raise SqlKhongAnToan("Không phân tích được cú pháp câu SQL.") from e
    if len(cau) != 1:
        raise SqlKhongAnToan("Chỉ được đúng một câu lệnh.")
    cay = cau[0]
    if not isinstance(cay, (exp.Select, exp.SetOperation)):
        raise SqlKhongAnToan("Chỉ được dùng câu truy vấn SELECT.")

    ten_cte = {c.alias_or_name.lower() for c in cay.find_all(exp.CTE)}
    cho_phep = {v.lower() for v in view_cho_phep}
    for nut in cay.walk():
        if isinstance(nut, CAU_LENH_CAM):
            raise SqlKhongAnToan(f"Không được dùng lệnh {type(nut).__name__.upper()}.")
        if isinstance(nut, exp.Table):
            if isinstance(nut.this, exp.Func):
                continue                                             # hàm trả về bảng, tên hàm được kiểm ở dưới
            ten = ".".join(p.name for p in nut.parts).lower()
            if ten not in cho_phep and not ("." not in ten and ten in ten_cte):
                raise SqlKhongAnToan(f"Chỉ được đọc các view của schema mart, không được đọc {ten}.")
        elif isinstance(nut, exp.Func) and _ten_ham(nut) not in HAM_CHO_PHEP:
            raise SqlKhongAnToan(f"Hàm {_ten_ham(nut)} không nằm trong danh sách cho phép.")

    gioi_han = cay.args.get("limit")
    try:
        hien_tai = int(gioi_han.expression.name) if gioi_han is not None else None
    except (AttributeError, ValueError):
        hien_tai = None
    if hien_tai is None or hien_tai > so_dong:
        cay = cay.limit(so_dong, copy=True)
    return cay.sql(dialect="postgres", comments=False)
