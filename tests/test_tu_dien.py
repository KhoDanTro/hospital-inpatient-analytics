"""Mọi cột dw và mart đều có chú thích trong cơ sở dữ liệu, và tệp Markdown đã lưu không lỗi thời."""
import psycopg2

from etl.cau_hinh import GOC
from etl.tu_dien import ghi_markdown


def test_moi_cot_deu_co_chu_thich(kho_gia):
    thieu = kho_gia.hoi("""SELECT table_schema, table_name, column_name FROM information_schema.columns WHERE table_schema IN ('dw', 'mart')
                           AND COALESCE(col_description((table_schema || '.' || table_name)::REGCLASS, ordinal_position), '') = ''""")
    assert thieu == []


def test_moi_view_mart_noi_ro_mot_dong_la_gi(kho_gia):
    mo_ta = dict(kho_gia.hoi("SELECT viewname, obj_description(('mart.' || viewname)::REGCLASS) FROM pg_views WHERE schemaname = 'mart'"))
    assert len(mo_ta) == 9 and all(m.startswith("1 dòng = ") for m in mo_ta.values())


def test_tep_markdown_khong_loi_thoi(kho_gia):
    tep = GOC / "docs" / "TU_DIEN_DU_LIEU.md"
    da_luu = tep.read_text(encoding="utf-8")
    with psycopg2.connect(kho_gia.dsn) as conn, conn.cursor() as cur:
        moi = ghi_markdown(cur).read_text(encoding="utf-8")
    assert moi == da_luu, "Chạy `python -m etl tu-dien` rồi commit lại"
