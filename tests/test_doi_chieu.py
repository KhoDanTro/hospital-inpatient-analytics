"""Tính lại các con số chính từ tệp CSV gốc bằng pandas, theo một lối viết khác hẳn SQL, rồi so với kho.

Nếu hai cách tính độc lập ra cùng kết quả thì lỗi còn lại chỉ có thể nằm ở định nghĩa, không nằm ở câu lệnh.
"""
import re

import numpy as np
import pandas as pd
import pytest

from etl.cau_hinh import REF_DIR

THEO_DOI = {"EU OBSERVATION", "DIRECT OBSERVATION", "AMBULATORY OBSERVATION"}
THEO_HEN = {"ELECTIVE", "SURGICAL SAME DAY ADMISSION"}


@pytest.fixture(scope="module")
def csv(kho_that):
    def doc(ten, ngay=(), **kw):
        return pd.read_csv(kho_that.thu_muc / f"{ten}.csv.gz", parse_dates=list(ngay), low_memory=False, **kw)
    return doc


@pytest.fixture(scope="module")
def luot(csv):
    a = csv("hosp/admissions", ["admittime", "dischtime", "deathtime", "edregtime", "edouttime"])
    a["ra"] = a.deathtime.fillna(a.dischtime)
    return a.sort_values(["subject_id", "admittime"]).reset_index(drop=True)


@pytest.fixture(scope="module")
def dot(csv, luot):
    """Gộp đợt bằng vòng lặp thường, dễ kiểm bằng mắt."""
    ngay_mat = csv("hosp/patients", ["dod"]).set_index("subject_id").dod
    cap_cuu = csv("hosp/transfers", ["intime"]).query("eventtype == 'ED'")
    cap_cuu = cap_cuu.sort_values("intime").drop_duplicates(["subject_id", "hadm_id", "transfer_id"])
    cap_cuu = pd.concat([cap_cuu[cap_cuu.hadm_id.notna()].drop_duplicates("hadm_id"), cap_cuu[cap_cuu.hadm_id.isna()]])
    dx = csv("hosp/diagnoses_icd", dtype={"icd_code": str})
    mau = pd.read_csv(REF_DIR / "charlson_lace.csv")
    dots = []
    for sid, nhom in luot.groupby("subject_id"):
        ds = []
        for r in nhom.itertuples():
            if ds and (r.admittime - ds[-1]["ra"]).total_seconds() <= 3600:
                ds[-1]["hadm"].append(r.hadm_id)
                ds[-1].update(ra=r.ra, noi_ra=r.discharge_location, chet=max(ds[-1]["chet"], r.hospital_expire_flag))
                ds[-1]["loai"].append(r.admission_type)
            else:
                ds.append(dict(subject_id=sid, episode_id=r.hadm_id, hadm=[r.hadm_id], vao=r.admittime, ra=r.ra, noi_ra=r.discharge_location,
                               chet=r.hospital_expire_flag, loai=[r.admission_type],
                               den=min(r.admittime, r.edregtime if pd.notna(r.edregtime) else r.admittime)))
        dots += ds
    for d in dots:
        d["noi_tru"] = any(x not in THEO_DOI for x in d["loai"])
        d["hen"] = d["loai"][0] in THEO_HEN
    for d in dots:
        sau = [x for x in dots if x["subject_id"] == d["subject_id"] and x["noi_tru"] and x["vao"] > d["vao"]]
        ke = min(sau, key=lambda x: x["vao"]) if sau else None
        trong_30 = ke is not None and (ke["vao"] - d["ra"]).total_seconds() <= 30 * 86400
        d["mau_so"] = d["noi_tru"] and not d["chet"] and d["noi_ra"] not in ("AGAINST ADVICE", "ACUTE HOSPITAL")
        d["quay_lai"], d["quay_lai_ngoai_kh"] = trong_30, trong_30 and not ke["hen"]
        mat = ngay_mat[d["subject_id"]]
        d["mat_30"] = pd.notna(mat) and (mat - d["ra"].normalize()).days <= 30
        # LACE
        ngay = (d["ra"] - d["vao"]).total_seconds() / 86400
        diem_l = 0 if ngay < 1 else int(ngay) if ngay < 4 else 4 if ngay < 7 else 5 if ngay < 14 else 7
        ma = dx[dx.hadm_id.isin(d["hadm"])]
        co = {m.nhom: m.diem_lace for m in mau.itertuples()
              if any(re.match(m.mau, c.strip()) for c in ma[ma.icd_version == m.icd_version].icd_code)}
        if "gan_nang" in co:
            co.pop("gan_nhe", None)
        if "di_can" in co:
            co.pop("ung_thu", None)
        kem = sum(co.values())
        ed = cap_cuu[(cap_cuu.subject_id == d["subject_id"]) & (cap_cuu.intime < d["den"])
                     & (cap_cuu.intime >= d["vao"] - pd.DateOffset(months=6))]
        d["lace"] = diem_l + (0 if d["hen"] else 3) + (5 if kem >= 4 else kem) + min(len(ed), 4)
    return pd.DataFrame(dots).set_index("episode_id").sort_index()


def test_so_dong(kho_that, csv):
    for bang, ten in (("fact_admission", "hosp/admissions"), ("fact_diagnosis", "hosp/diagnoses_icd"), ("fact_icu_stay", "icu/icustays"),
                      ("fact_prescription", "hosp/prescriptions"), ("fact_lab_result", "hosp/labevents")):
        assert kho_that.mot(f"SELECT COUNT(*) FROM dw.{bang}") == len(csv(ten)), bang


def test_dot_dieu_tri_va_tai_nhap_vien(kho_that, dot):
    kho = kho_that.bang("SELECT * FROM mart.dm_episode").set_index("episode_id").sort_index()
    assert list(kho.index) == list(dot.index)
    assert (kho.is_index == dot.mau_so.astype(int)).all()
    trong = dot.mau_so
    assert (kho.is_readmit_30d[trong] == dot.quay_lai_ngoai_kh[trong].astype(int)).all()
    assert (kho.is_readmit_30d_any[trong] == dot.quay_lai[trong].astype(int)).all()
    assert (kho.is_death_30d[trong] == dot.mat_30[trong].astype(int)).all()
    assert (trong.sum(), dot.quay_lai_ngoai_kh[trong].sum()) == (212, 41)


def test_diem_lace_tung_dot(kho_that, dot):
    kho = kho_that.bang("SELECT episode_id, lace_score FROM mart.dm_episode").set_index("episode_id").lace_score.sort_index()
    khac = kho[kho != dot.lace]
    assert khac.empty, khac


def test_boi_canh_xet_nghiem(kho_that, csv, luot):
    """Ghép xét nghiệm với lượt nằm viện bằng phép nối đầy đủ rồi lọc, thay cho LATERAL trong SQL."""
    xn = csv("hosp/labevents", ["charttime"])
    luot = luot.assign(dau=luot[["admittime", "edregtime"]].min(axis=1))
    trong = xn[xn.hadm_id.isna()][["labevent_id", "subject_id", "charttime"]]
    noi = trong.merge(luot[["subject_id", "hadm_id", "dau", "ra"]], on="subject_id")
    noi = noi[(noi.charttime >= noi.dau) & (noi.charttime <= noi.ra)].sort_values("dau").drop_duplicates("labevent_id")
    xn["hadm"] = xn.hadm_id.fillna(xn.labevent_id.map(noi.set_index("labevent_id").hadm_id))
    xn["vao"] = xn.hadm.map(luot.set_index("hadm_id").admittime)
    ed = csv("hosp/transfers", ["intime", "outtime"]).query("eventtype == 'ED' and hadm_id.isna()")
    noi = xn[xn.hadm.isna()][["labevent_id", "subject_id", "charttime"]].merge(ed[["subject_id", "intime", "outtime"]], on="subject_id")
    kham = set(noi[(noi.charttime >= noi.intime) & (noi.charttime <= noi.outtime)].labevent_id)
    nhan = np.select([xn.hadm.notna() & (xn.charttime >= xn.vao), xn.hadm.notna(), xn.labevent_id.isin(kham)],
                     ["Nội trú", "Cấp cứu trước nhập viện", "Cấp cứu rồi về"], "Ngoại trú")
    kho = kho_that.bang("SELECT labevent_id, lab_context, is_abnormal FROM dw.fact_lab_result").set_index("labevent_id").sort_index()
    pandas = pd.Series(nhan, index=xn.labevent_id).sort_index()
    assert (kho.lab_context == pandas).all()

    ket_luan_duoc = xn.valuenum.notna() & (xn.ref_range_lower.notna() | xn.ref_range_upper.notna())
    bt = (xn.flag.eq("abnormal") | (xn.valuenum < xn.ref_range_lower) | (xn.valuenum > xn.ref_range_upper)).astype(float)
    bt = pd.Series(np.where(ket_luan_duoc, bt, np.nan), index=xn.labevent_id).sort_index()
    pd.testing.assert_series_equal(kho.is_abnormal.astype(float), bt, check_names=False)


def test_thoi_gian_cap_cuu_va_ngay_nam(kho_that, luot):
    kho = kho_that.bang("SELECT hadm_id, los_days, ed_wait_hours, ed_boarding_hours FROM mart.dm_admission").set_index("hadm_id").astype(float)
    l = luot.set_index("hadm_id").loc[kho.index]

    def gio(a, b):
        return (a - b).dt.total_seconds() / 3600
    dung = (l.edregtime <= l.admittime) & (l.edouttime >= l.admittime)
    assert np.allclose(kho.los_days, gio(l.ra, l.admittime) / 24, atol=0.0051)
    assert np.allclose(kho.ed_wait_hours, gio(l.admittime, l.edregtime).where(dung), atol=0.0051, equal_nan=True)
    assert np.allclose(kho.ed_boarding_hours, gio(l.edouttime, l.admittime).where(dung), atol=0.0051, equal_nan=True)


def test_thu_tu_nhom_benh_pho_bien(kho_that, csv):
    """Số lượt có mặt từng nhóm bệnh sau khi quy ICD-9 về ICD-10."""
    dx = csv("hosp/diagnoses_icd", dtype={"icd_code": str})
    quy = pd.read_csv(REF_DIR / "icd9_sang_icd10.csv", dtype=str).set_index("icd9_code").icd10_code
    ma = dx.icd_code.str.strip()
    dx["nhom"] = np.where(dx.icd_version == 10, ma, ma.map(quy))
    dem = dx.assign(nhom=dx.nhom.str[:3]).groupby("nhom").hadm_id.nunique()
    kho = dict(kho_that.hoi("SELECT icd10_category, COUNT(DISTINCT hadm_id) FROM mart.dm_diagnosis WHERE icd10_category <> 'N/A' GROUP BY 1"))
    assert dem.to_dict() == kho
    assert (kho["E78"], kho["E11"], kho["I10"]) == (139, 110, 100)
