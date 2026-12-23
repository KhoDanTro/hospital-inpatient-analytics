"""Từ điển dữ liệu sinh từ chú thích cuối dòng trong sql/02_dw_ddl.sql – một nguồn duy nhất, không chép tay hai nơi."""
import re

from .cau_hinh import GOC, SQL_DIR

_BANG = re.compile(r"CREATE TABLE dw\.(\w+) \((.*?)\n\);", re.S)
_COT = re.compile(r"^  ([a-z_0-9]+)\s+([A-Z]+(?:\([\d,]+\))?)(.*?)--\s*(.+?)\s*$")
_BO_QUA = ("UNIQUE", "PRIMARY")


def doc_ddl():
    """Trả về {bảng: (mô tả bảng, [(cột, kiểu, mô tả)])}."""
    text = (SQL_DIR / "02_dw_ddl.sql").read_text(encoding="utf-8")
    ra = {}
    for m in _BANG.finditer(text):
        truoc = text[:m.start()].rstrip().splitlines()
        mo_ta = []
        while truoc and truoc[-1].startswith("--") and "=====" not in truoc[-1]:
            mo_ta.insert(0, truoc.pop().lstrip("- ").strip())
        cot = []
        for dong in m.group(2).splitlines():
            if not dong.strip() or dong.strip().startswith(_BO_QUA):
                continue
            c = _COT.match(dong)
            if not c:
                raise ValueError(f"Cột thiếu chú thích ở dw.{m.group(1)}: {dong.strip()}")
            cot.append((c.group(1), c.group(2), c.group(4)))
        ra[m.group(1)] = (" ".join(mo_ta), cot)
    return ra


def cau_lenh_comment(schema="dw"):
    ra = []
    for bang, (mo_ta, cot) in doc_ddl().items():
        if mo_ta:
            ra.append(f"COMMENT ON TABLE {schema}.{bang} IS '{mo_ta.replace(chr(39), chr(39) * 2)}';")
        for ten, _, chu_thich in cot:
            ra.append(f"COMMENT ON COLUMN {schema}.{bang}.{ten} IS '{chu_thich.replace(chr(39), chr(39) * 2)}';")
    return "\n".join(ra)


def chu_thich_mart(cur, schema="mart_moi", kho="dw_moi"):
    """Cột mart còn thiếu chú thích thì lấy từ cột cùng tên của bảng dw. Vẫn còn cột không có chú thích thì báo lỗi."""
    cur.execute("""
        SELECT format('COMMENT ON COLUMN %%I.%%I.%%I IS %%L', v.table_schema, v.table_name, v.column_name, d.mo_ta)
        FROM information_schema.columns v
        LEFT JOIN LATERAL (                       -- trùng tên thì ưu tiên bảng sự kiện mà view đọc
            SELECT col_description((c.table_schema || '.' || c.table_name)::REGCLASS, c.ordinal_position) AS mo_ta
            FROM information_schema.columns c
            JOIN information_schema.view_table_usage u ON u.table_schema = c.table_schema AND u.table_name = c.table_name
                                                      AND u.view_schema = v.table_schema AND u.view_name = v.table_name
            WHERE c.table_schema = %(kho)s AND c.column_name = v.column_name
            ORDER BY c.table_name LIKE 'fact%%' DESC, c.table_name LIMIT 1) d ON TRUE
        WHERE v.table_schema = %(schema)s AND col_description((v.table_schema || '.' || v.table_name)::REGCLASS, v.ordinal_position) IS NULL
          AND d.mo_ta IS NOT NULL""", {"schema": schema, "kho": kho})
    for (lenh,) in cur.fetchall():
        cur.execute(lenh)
    cur.execute("""SELECT table_name || '.' || column_name FROM information_schema.columns WHERE table_schema = %s
                   AND col_description((table_schema || '.' || table_name)::REGCLASS, ordinal_position) IS NULL""", (schema,))
    thieu = [r[0] for r in cur.fetchall()]
    if thieu:
        raise ValueError(f"Cột mart chưa có chú thích: {', '.join(thieu)}")


def ghi_markdown(cur):
    """Viết docs/TU_DIEN_DU_LIEU.md từ chú thích đang có trong cơ sở dữ liệu."""
    cur.execute("""
        SELECT c.table_schema, c.table_name, obj_description((c.table_schema || '.' || c.table_name)::REGCLASS), c.column_name,
               CASE c.udt_name WHEN 'int2' THEN 'SMALLINT' WHEN 'int4' THEN 'INT' WHEN 'int8' THEN 'BIGINT' WHEN 'bool' THEN 'BOOLEAN'
                    WHEN 'bpchar' THEN 'CHAR' ELSE UPPER(c.udt_name) END,
               col_description((c.table_schema || '.' || c.table_name)::REGCLASS, c.ordinal_position)
        FROM information_schema.columns c WHERE c.table_schema IN ('mart', 'dw') ORDER BY c.table_schema DESC, c.table_name, c.ordinal_position""")
    bang = {}
    for schema, ten, mo_ta, cot, kieu, chu_thich in cur.fetchall():
        bang.setdefault((schema, ten, mo_ta), []).append(f"| `{cot}` | {kieu} | {chu_thich.replace('|', '·')} |")
    dem = {k: sum(b[1].startswith(k) for b in bang) for k in ("dm_", "dim_", "fact_")}
    dong = ["# Từ điển dữ liệu", "",
            "Tệp sinh tự động bằng `python -m etl tu-dien` từ chú thích trong `sql/02_dw_ddl.sql` và `sql/04_data_marts.sql`. Không sửa tay.", "",
            f"{dem['dm_']} view cho báo cáo, {dem['dim_']} bảng chiều, {dem['fact_']} bảng sự kiện. Các view mart là chỗ nên bắt đầu đọc.", ""]
    for (schema, ten, mo_ta), cot in bang.items():
        dong += [f"## `{schema}.{ten}`", "", mo_ta or "", "", "| Cột | Kiểu | Mô tả |", "|---|---|---|", *cot, ""]
    tep = GOC / "docs" / "TU_DIEN_DU_LIEU.md"
    tep.parent.mkdir(exist_ok=True)
    tep.write_text("\n".join(dong), encoding="utf-8", newline="\n")
    return tep
