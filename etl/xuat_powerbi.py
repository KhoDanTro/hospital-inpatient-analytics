"""Xuất mọi thứ Power BI cần vào data/powerbi/:   python -m etl powerbi

  *.csv             các bảng sao, đủ dùng cho bốn trang báo cáo
  mo_hinh.tmdl      bảng, quan hệ, độ đo và mô tả cột, dán vào TMDL view của Power BI Desktop
  kiem_tra.dax      một câu truy vấn trả về giá trị mọi độ đo cạnh giá trị đúng, dán vào DAX query view

Công thức độ đo và danh sách quan hệ nằm ở dashboard/do_luong.py. Mô tả cột lấy từ chú thích trong cơ sở dữ liệu.
"""
import csv

from .cau_hinh import GOC

KIEU = {"int2": ("int64", "Int64.Type"), "int4": ("int64", "Int64.Type"), "int8": ("int64", "Int64.Type"), "numeric": ("double", "type number"),
        "float8": ("double", "type number"), "bool": ("boolean", "type logical")}
CHU = ("string", "type text")


def _ten(t):
    return t if t.isidentifier() and t.isascii() else f"'{t}'"


def _bang_tmdl(ten, cot, mo_ta, do_do, sap_xep):
    """cot: [(tên, kiểu trong PostgreSQL)]"""
    kieu = {c: KIEU.get(k, CHU) for c, k in cot}
    d = [f"\ttable {ten}", ""]
    for _, m, dax, dinh_dang, _ in (x for x in do_do if x[0] == ten):
        d += [f"\t\tmeasure {_ten(m)} = {dax}", f"\t\t\tformatString: {dinh_dang}", ""]
    for c, _ in cot:
        if mo_ta.get(c):
            d.append(f"\t\t/// {mo_ta[c]}")
        d += [f"\t\tcolumn {c}", f"\t\t\tdataType: {kieu[c][0]}", *(["\t\t\tisHidden"] if c.endswith("_key") or c in sap_xep.values() else []),
              "\t\t\tsummarizeBy: none", f"\t\t\tsourceColumn: {c}",
              *([f"\t\t\tsortByColumn: {sap_xep[ten, c]}"] if (ten, c) in sap_xep else []), ""]
    doi_kieu = ", ".join(f'{{"{c}", {kieu[c][1]}}}' for c, _ in cot)
    d += [f"\t\tpartition {ten} = m", "\t\t\tmode: import", "\t\t\tsource =",
          "\t\t\t\tlet",
          f'\t\t\t\t\tTep = Csv.Document(File.Contents(ThuMucDuLieu & "\\{ten}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
          "\t\t\t\t\tTieuDe = Table.PromoteHeaders(Tep, [PromoteAllScalars = true]),",
          '\t\t\t\t\tTrong = Table.ReplaceValue(TieuDe, "", null, Replacer.ReplaceValue, Table.ColumnNames(TieuDe)),',
          f'\t\t\t\t\tKieu = Table.TransformColumnTypes(Trong, {{{doi_kieu}}}, "en-US")',
          "\t\t\t\tin", "\t\t\t\t\tKieu", ""]
    return d


def xuat(cur, in_ra=print):
    from dashboard.do_luong import BANG, DO_DO, QUAN_HE, SAP_XEP
    thu_muc = GOC / "data" / "powerbi"
    thu_muc.mkdir(parents=True, exist_ok=True)
    cur.execute("""SELECT column_name, MAX(col_description((table_schema || '.' || table_name)::REGCLASS, ordinal_position))
                   FROM information_schema.columns WHERE table_schema = 'dw' GROUP BY 1""")
    mo_ta = dict(cur.fetchall())
    cur.execute("SELECT oid, typname FROM pg_type")
    ten_kieu = dict(cur.fetchall())
    tmdl = ["createOrReplace", "",
            f'\texpression ThuMucDuLieu = "{thu_muc}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]', ""]
    for ten, cau in BANG.items():
        cur.execute(cau or (GOC / "phan_tich" / "cau_hoi_4_xet_nghiem_lap_lai.sql").read_text(encoding="utf-8"))
        cot = [(c.name, ten_kieu[c.type_code]) for c in cur.description]
        dong = cur.fetchall()
        with open(thu_muc / f"{ten}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow([c for c, _ in cot])
            w.writerows([["" if v is None else str(v).lower() if isinstance(v, bool) else v for v in r] for r in dong])
        in_ra(f"  {ten:<20}{len(dong):>8,} dòng")
        tmdl += _bang_tmdl(ten, cot, mo_ta, DO_DO, SAP_XEP)
    tmdl += ["\ttable 'Ngưỡng LACE'", "", "\t\tcolumn 'Ngưỡng'", "\t\t\tdataType: int64", "\t\t\tsummarizeBy: none", "\t\t\tsourceColumn: [Value]", "",
             "\t\tpartition 'Ngưỡng LACE' = calculated", "\t\t\tmode: import", "\t\t\tsource = GENERATESERIES ( 0, 19, 1 )", ""]
    for i, (nhieu, mot, bat) in enumerate(QUAN_HE, 1):
        tmdl += [f"\trelationship qh_{i:02d}", *([] if bat else ["\t\tisActive: false"]), f"\t\tfromColumn: {nhieu}", f"\t\ttoColumn: {mot}", ""]
    (thu_muc / "mo_hinh.tmdl").write_text("\n".join(tmdl), encoding="utf-8-sig", newline="\n")      # có BOM để Notepad đọc đúng tiếng Việt
    dong = ",\n        ".join(f'( "{m}", [{m}], {dung} )' for _, m, _, _, dung in DO_DO)
    (thu_muc / "kiem_tra.dax").write_text(
        "// Chạy trong DAX query view khi chưa chọn bộ lọc nào. Cột [Khớp] phải là TRUE ở mọi dòng.\n"
        f"EVALUATE\nSELECTCOLUMNS (\n    {{\n        {dong}\n    }},\n"
        '    "Độ đo", [Value1],\n    "Power BI", [Value2],\n    "Giá trị đúng", [Value3],\n'
        '    "Khớp", ABS ( [Value2] - [Value3] ) <= IF ( [Value3] >= 2, 0.06, 0.0001 )\n)\n', encoding="utf-8-sig", newline="\n")
    in_ra(f"Đã ghi vào {thu_muc}. Các bước tiếp theo: dashboard/README.md")
