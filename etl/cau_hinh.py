"""Cấu hình đọc từ biến môi trường hoặc tệp .env ở thư mục gốc (không cần thư viện ngoài)."""
import os
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent
SQL_DIR = GOC / "sql"
REF_DIR = GOC / "ref"

# 12 trong 31 tệp của bộ dữ liệu: chỉ nạp tệp có câu hỏi phân tích dùng tới
TEP_NGUON = [
    "hosp/patients", "hosp/admissions", "hosp/transfers", "hosp/services", "hosp/diagnoses_icd",
    "hosp/d_icd_diagnoses", "hosp/drgcodes", "hosp/prescriptions", "hosp/labevents", "hosp/d_labitems",
    "icu/icustays", "icu/chartevents",
]


def _doc_env():
    tep = GOC / ".env"
    if tep.exists():
        for dong in tep.read_text(encoding="utf-8").splitlines():
            dong = dong.strip()
            if dong and not dong.startswith("#") and "=" in dong:
                k, v = dong.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def dsn() -> str:
    _doc_env()
    gia_tri = os.environ.get("DW_DSN")
    if not gia_tri:
        raise SystemExit("Chưa có DW_DSN. Chép .env.example thành .env rồi điền chuỗi kết nối PostgreSQL.")
    return gia_tri


def thu_muc_du_lieu() -> Path:
    _doc_env()
    return Path(os.environ.get("MIMIC_DIR") or GOC / "data" / "mimic-iv-demo-2.2")
