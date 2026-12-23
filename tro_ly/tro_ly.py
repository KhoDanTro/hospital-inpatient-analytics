"""Lõi của trợ lý: câu hỏi tiếng Việt -> SQL trên schema mart -> bảng số -> nhận xét ngắn.

Mô hình ngôn ngữ chỉ làm hai việc: viết SQL và viết nhận xét. SQL phải qua bao_ve.kiem_tra; nhận xét chỉ được giữ lại nếu
mọi con số trong đó có thật trong bảng kết quả.
"""
import os
import re
import time
from dataclasses import dataclass, field

import pandas as pd
import psycopg2

from .bao_ve import SqlKhongAnToan, kiem_tra
from .ngu_nghia import QUY_UOC, VI_DU, mo_ta_kho

TU_CHOI = "KHONG_TRA_LOI"
SO = re.compile(r"\d+(?:[.,]\d+)*")


@dataclass
class TraLoi:
    cau_hoi: str
    sql: str = ""
    bang: pd.DataFrame | None = None
    ly_do: str = ""                      # vì sao không có bảng: ngoài phạm vi, bị chặn, hoặc lỗi SQL
    nhan_xet: str = ""
    so_lan_sua: int = 0
    giay: float = 0.0
    tu_choi: bool = field(default=False)


class TroLy:
    def __init__(self, dsn, goi_mo_hinh, day_du=True):
        """goi_mo_hinh: hàm nhận danh sách tin nhắn [{'role', 'content'}], trả về chuỗi. Tách ra để kiểm thử không cần mạng."""
        self.dsn, self.goi = dsn, goi_mo_hinh
        with self._phien() as cur:
            self._kiem_tra_quyen(cur)
            self.view, mo_ta = mo_ta_kho(cur, day_du)
        vi_du = "\n\n".join(f"Câu hỏi: {q}\n<sql>{s}</sql>" for q, s in VI_DU)
        self.chi_dan = (
            "Bạn viết SQL PostgreSQL trả lời câu hỏi về một kho dữ liệu bệnh viện. Chỉ dùng các view sau:\n" + mo_ta + "\n"
            + (QUY_UOC if day_du else "")
            + f"\nVÍ DỤ\n{vi_du}\n\nTrả lời đúng hai thẻ, không thêm gì khác:\n<sql>một câu SELECT duy nhất</sql>\n<giai_thich>một câu tiếng Việt</giai_thich>\n"
            + f"Nếu các view trên không đủ để trả lời, hoặc yêu cầu không phải là đọc số liệu, ghi <sql>{TU_CHOI}</sql> và nêu lý do trong <giai_thich>.")

    # ---------------------------------------------------------------------------------------------- cơ sở dữ liệu
    def _phien(self):
        return _PhienChiDoc(self.dsn)

    @staticmethod
    def _kiem_tra_quyen(cur):
        """Từ chối khởi động nếu tài khoản có quyền rộng hơn mức cần: đây là lớp bảo vệ quyết định."""
        cur.execute("""SELECT rolsuper OR rolcreaterole OR rolcreatedb,
                              EXISTS (SELECT 1 FROM pg_namespace WHERE nspname IN ('ods', 'stg', 'dw', 'meta') AND has_schema_privilege(oid, 'USAGE'))
                       FROM pg_roles WHERE rolname = current_user""")
        quan_tri, doc_rong = cur.fetchone()
        if quan_tri or doc_rong:
            raise PermissionError("Tài khoản của trợ lý phải chỉ đọc được schema mart. Tạo bằng tro_ly/tao_tai_khoan.sql rồi sửa TRO_LY_DSN.")

    def chay(self, sql):
        with self._phien() as cur:
            cur.execute(kiem_tra(sql, self.view))
            bang = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
        return bang.apply(lambda c: pd.to_numeric(c) if c.map(lambda v: type(v).__name__ == "Decimal").any() else c)

    # ---------------------------------------------------------------------------------------------- một câu hỏi
    def hoi(self, cau_hoi, lich_su=(), nhan_xet=True, sua_toi_da=2):
        t0, kq = time.time(), TraLoi(cau_hoi)
        tin = [{"role": "system", "content": self.chi_dan}]
        for q, s in lich_su[-3:]:
            tin += [{"role": "user", "content": q}, {"role": "assistant", "content": f"<sql>{s}</sql>"}]
        tin.append({"role": "user", "content": cau_hoi})
        for lan in range(sua_toi_da + 1):
            tra_loi = self.goi(tin)
            kq.sql, kq.so_lan_sua, giai_thich = _the(tra_loi, "sql"), lan, _the(tra_loi, "giai_thich")
            if not kq.sql or TU_CHOI in kq.sql.upper():
                kq.tu_choi, kq.ly_do = True, giai_thich or "Câu hỏi nằm ngoài phạm vi dữ liệu."
                break
            try:
                kq.bang, kq.ly_do = self.chay(kq.sql), ""
                break
            except SqlKhongAnToan as e:                      # không cho sửa: tránh dạy mô hình cách lách
                kq.tu_choi, kq.ly_do = True, f"Câu SQL bị chặn: {e}"
                break
            except psycopg2.Error as e:
                kq.ly_do = str(e).splitlines()[0]
                tin += [{"role": "assistant", "content": tra_loi},
                        {"role": "user", "content": f"PostgreSQL báo lỗi: {kq.ly_do}\nSửa lại câu SQL, trả lời đúng định dạng."}]
        if nhan_xet and kq.bang is not None and len(kq.bang):
            kq.nhan_xet = self._viet_nhan_xet(cau_hoi, kq.bang)
        kq.giay = round(time.time() - t0, 1)
        return kq

    def _viet_nhan_xet(self, cau_hoi, bang):
        van_ban = self.goi([
            {"role": "system", "content": "Viết 1–2 câu tiếng Việt trả lời câu hỏi, chỉ dùng số có trong bảng, không suy ra nguyên nhân, không tính thêm."},
            {"role": "user", "content": f"Câu hỏi: {cau_hoi}\nKết quả:\n{bang.head(30).to_csv(index=False)}"}]).strip()
        return van_ban if so_co_that(van_ban, bang, cau_hoi) else ""


class _PhienChiDoc:
    """Kết nối chỉ đọc, giới hạn 15 giây, luôn huỷ giao dịch khi xong."""
    def __init__(self, dsn):
        self.dsn = dsn

    def __enter__(self):
        self.conn = psycopg2.connect(self.dsn)
        self.conn.set_session(readonly=True)
        cur = self.conn.cursor()
        cur.execute("SET LOCAL statement_timeout = '15s'")
        return cur

    def __exit__(self, *_):
        self.conn.rollback()
        self.conn.close()


def _the(van_ban, ten):
    m = re.search(rf"<{ten}>(.*?)</{ten}>", van_ban or "", re.S | re.I)
    return re.sub(r"^```(?:sql)?|```$", "", m.group(1).strip()).strip() if m else ""


def so_co_that(van_ban, bang, cau_hoi=""):
    """Mọi con số trong nhận xét phải có trong bảng (cho phép làm tròn), trong câu hỏi, hoặc là số dòng của bảng."""
    that = {float(len(bang))}
    for cot in bang.columns:
        for v in bang[cot]:
            if isinstance(v, (int, float)) and not isinstance(v, bool) and pd.notna(v):
                that.add(float(v))
            else:
                that |= {x for s in SO.findall(str(v)) for x in _doc_so(s)}
    that |= {x for s in SO.findall(f"{cau_hoi} {' '.join(map(str, bang.columns))}") for x in _doc_so(s)}
    for s in SO.findall(van_ban):
        le = len(re.split(r"[.,]", s)[-1]) if re.search(r"[.,]\d{1,2}$", s) else 0
        if not any(abs(round(t, le) - x) < 10 ** -(le + 3) for x in _doc_so(s) for t in that):
            return False
    return True


def _doc_so(s):
    """'1.234,5' và '1,234.5' đều đọc được; '12.345' có thể là 12345 hoặc 12,345 nên trả về cả hai."""
    ung_vien = {s.replace(".", "").replace(",", "."), s.replace(",", "")}
    ra = set()
    for u in ung_vien:
        try:
            ra.add(float(u))
        except ValueError:
            pass
    return ra


def mo_hinh_tu_env():
    """Gọi bất kỳ dịch vụ nào theo chuẩn OpenAI (Gemini, Ollama, OpenAI…). Cấu hình trong .env."""
    from openai import OpenAI, RateLimitError
    may_khach = OpenAI(base_url=os.environ.get("LLM_BASE_URL"), api_key=os.environ.get("LLM_API_KEY", "khong-can"), timeout=120)
    ten = os.environ["LLM_MODEL"]

    def goi(tin):
        for lan in range(6):
            try:
                return may_khach.chat.completions.create(model=ten, messages=tin, temperature=0).choices[0].message.content or ""
            except RateLimitError:
                if lan == 5:
                    raise
                time.sleep(20 * (lan + 1))                   # gói miễn phí giới hạn số lần gọi mỗi phút
    goi.ten = ten
    return goi
