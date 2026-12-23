"""Những gì mô hình ngôn ngữ được biết về kho: mô tả view và cột, quy ước tính chỉ số, ba ví dụ.

Mô tả view và cột KHÔNG chép ở đây mà đọc từ chú thích trong cơ sở dữ liệu (cùng nguồn với docs/TU_DIEN_DU_LIEU.md),
nên sửa định nghĩa ở một chỗ là từ điển, Power BI và trợ lý cùng đổi theo.
"""

QUY_UOC = """
QUY ƯỚC TÍNH CHỈ SỐ
- Nói "nằm viện", "nội trú" thì chỉ tính nằm viện thật: dm_admission với encounter_class = 'INPATIENT', hoặc dm_episode với is_inpatient = 1.
- Số ngày nằm viện, tái nhập viện, LACE tính theo ĐỢT (dm_episode), không theo lượt. Tái nhập viện chỉ tính trên is_index = 1.
- "Giờ bệnh nhân đến" là ed_arrival_hour. admit_hour là giờ làm thủ tục nhập viện.
- Đếm bệnh theo category_name và COUNT(DISTINCT hadm_id), bỏ is_status_code khi hỏi về bệnh.
- Thuốc: chỉ tính is_medication = 1. Xét nghiệm trong lúc nằm viện: lab_context = 'Nội trú'.
- is_abnormal, is_readmit_30d và các cột tương tự có thể NULL (không đủ dữ kiện hoặc ngoài mẫu số): dùng AVG để NULL tự bị loại, không COALESCE về 0.
- Ngày tháng đã bị dời ngẫu nhiên theo từng bệnh nhân: không trả lời câu hỏi theo tháng, quý, năm, mùa, thứ. Phân tích được giờ trong ngày,
  ngày thứ N và anchor_year_group.
TRÌNH BÀY
- Tỷ lệ trả về dạng phần trăm, làm tròn 1 chữ số: ROUND(100.0 * AVG(cot), 1). Số thập phân khác cũng làm tròn 1 chữ số.
- PERCENTILE_CONT trả về kiểu double precision, phải ép ::NUMERIC trước khi ROUND.
- Chỉ trả về các cột cần để trả lời. Tên cột tiếng Việt không dấu, viết thường, nối bằng gạch dưới.
"""

# Ba ví dụ chỉ để dạy định dạng trả lời, không trùng câu nào trong bộ đánh giá (có kiểm thử)
VI_DU = [
    ("Số lần vào ICU theo từng ca trực?",
     "SELECT icu_in_shift AS ca_truc, COUNT(*) AS so_lan FROM mart.dm_icu_stay GROUP BY 1 ORDER BY 2 DESC"),
    ("Bao nhiêu phần trăm thời gian giường thuộc khoa ngoại?",
     "SELECT ROUND(100.0 * SUM(bed_days) FILTER (WHERE unit_type = 'Khoa ngoại') / SUM(bed_days), 1) AS ty_le FROM mart.dm_bed_usage"),
    ("Doanh thu tháng trước là bao nhiêu?", "KHONG_TRA_LOI"),
]


def mo_ta_kho(cur, day_du=True):
    """Trả về (danh sách view, đoạn văn mô tả). day_du=False chỉ đưa tên và kiểu cột, dùng làm mốc so sánh khi đánh giá."""
    cur.execute("""
        SELECT c.table_schema || '.' || c.table_name, obj_description((c.table_schema || '.' || c.table_name)::REGCLASS), c.column_name, c.data_type,
               col_description((c.table_schema || '.' || c.table_name)::REGCLASS, c.ordinal_position)
        FROM information_schema.columns c WHERE c.table_schema = 'mart' ORDER BY 1, c.ordinal_position""")
    view, dong = [], []
    for ten, mo_ta, cot, kieu, chu_thich in cur.fetchall():
        if ten not in view:
            view.append(ten)
            dong.append(f"\n{ten}" + (f": {mo_ta}" if day_du else ""))
        gia_tri = ""
        if day_du and kieu in ("character varying", "text") and not cot.endswith("_id"):
            cur.execute(f'SELECT DISTINCT "{cot}" FROM {ten} WHERE "{cot}" IS NOT NULL ORDER BY 1 LIMIT 31')
            co = [r[0] for r in cur.fetchall()]
            gia_tri = f" [giá trị: {'; '.join(co)}]" if 0 < len(co) <= 30 else ""
        dong.append(f"- {cot} ({kieu})" + (f": {chu_thich}{gia_tri}" if day_du else ""))
    return view, "\n".join(dong)
