"""Bảng mã bệnh kèm (ref/charlson_lace.csv) phải cho đúng kết quả như truy vấn charlson.sql của MIT-LCP/mimic-code.

Tệp tests/mimic_code/charlson.sql là bản gốc của nhóm tác giả MIMIC (giấy phép MIT), không sửa; kiểm thử chỉ đổi tên bảng khi chạy.
Mỗi mã ICD được coi là một "lượt nhập viện" riêng, nhờ vậy so được trên toàn bộ từ điển chứ không chỉ các mã có phát sinh.
"""
from pathlib import Path

import psycopg2

TUONG_UNG = {
    "myocardial_infarct": "nhoi_mau_co_tim", "congestive_heart_failure": "suy_tim", "peripheral_vascular_disease": "mach_mau_ngoai_vi",
    "cerebrovascular_disease": "mach_mau_nao", "dementia": "sa_sut_tri_tue", "chronic_pulmonary_disease": "phoi_man",
    "rheumatic_disease": "mo_lien_ket", "mild_liver_disease": "gan_nhe", "severe_liver_disease": "gan_nang",
    "malignant_cancer": "ung_thu", "metastatic_solid_tumor": "di_can", "aids": "hiv",
}


def khac_biet(kho, nguon_ma):
    """Trả về các mã mà hai cách phân loại không thống nhất, và số mã đã so."""
    goc = (Path(__file__).parent / "mimic_code" / "charlson.sql").read_text(encoding="utf-8")
    for bang in ("mimiciv_hosp.diagnoses_icd", "mimiciv_hosp.admissions", "mimiciv_derived.age"):
        goc = goc.replace(f"`physionet-data.{bang}`", "tham_chieu_" + bang.split(".")[1])
    cap = ", ".join(f"('{nhom}', {cot} = 1)" for cot, nhom in TUONG_UNG.items())
    with psycopg2.connect(kho.dsn) as conn, conn.cursor() as cur:
        cur.execute(f"""
            CREATE TEMP TABLE tham_chieu_diagnoses_icd AS
              SELECT ROW_NUMBER() OVER () AS hadm_id, icd_code, icd_version FROM ({nguon_ma}) s;
            CREATE TEMP TABLE tham_chieu_admissions AS SELECT 1 AS subject_id, hadm_id FROM tham_chieu_diagnoses_icd;
            CREATE TEMP TABLE tham_chieu_age AS SELECT hadm_id, 0 AS age FROM tham_chieu_diagnoses_icd;
            CREATE TEMP TABLE chuan AS {goc.rstrip().rstrip(';')};
            SELECT d.icd_code, d.icd_version, v.nhom, v.theo_mimic
            FROM chuan c JOIN tham_chieu_diagnoses_icd d USING (hadm_id)
            CROSS JOIN LATERAL (VALUES {cap},
                 ('dai_thao_duong', diabetes_without_cc = 1 OR diabetes_with_cc = 1)) v(nhom, theo_mimic)
            JOIN ref.charlson_lace r ON r.nhom = v.nhom AND r.icd_version = d.icd_version
            WHERE v.theo_mimic <> (d.icd_code ~ r.mau)""")
        lech = cur.fetchall()
        cur.execute("SELECT COUNT(*) FROM chuan")
        return lech, cur.fetchone()[0]


def test_khop_mimic_code_tren_bang_quy_doi(kho_gia):
    lech, n = khac_biet(kho_gia, """SELECT icd9_code AS icd_code, 9 AS icd_version FROM ref.icd9_sang_icd10
                                    UNION SELECT icd10_code, 10 FROM ref.icd9_sang_icd10""")
    assert lech == [] and n > 20000


def test_khop_mimic_code_tren_toan_bo_tu_dien(kho_that):
    lech, n = khac_biet(kho_that, "SELECT icd_code, icd_version FROM stg.stg_d_icd_diagnoses")
    assert lech == [] and n == 109775
