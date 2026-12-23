-- 00 – BẢNG THAM CHIẾU (nạp từ thư mục ref/*.csv, xem ref/README.md về nguồn)
CREATE TABLE ref.icd9_sang_icd10 (icd9_code TEXT PRIMARY KEY, icd10_code TEXT NOT NULL, nguon TEXT NOT NULL);
CREATE TABLE ref.ten_nhom_icd10  (icd10_nhom TEXT PRIMARY KEY, ten_nhom TEXT NOT NULL);
CREATE TABLE ref.thuoc_atc       (drug_std TEXT PRIMARY KEY, hoat_chat TEXT NOT NULL, atc_code TEXT NOT NULL, la_dung_moi TEXT NOT NULL);
CREATE TABLE ref.charlson_lace   (nhom TEXT, icd_version SMALLINT, mau TEXT NOT NULL, diem_lace SMALLINT NOT NULL, ghi_chu TEXT,
                                  PRIMARY KEY (nhom, icd_version));
CREATE TABLE ref.lace_nguy_co    (diem SMALLINT PRIMARY KEY, nguy_co_ky_vong NUMERIC(4,3) NOT NULL);
