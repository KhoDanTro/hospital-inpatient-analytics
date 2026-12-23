-- =====================================================================
-- 02 – LƯỢC ĐỒ KHO (Galaxy schema): 13 bảng chiều, 7 bảng sự kiện
-- Quy ước: *_key là khoá thay thế; khoá 0 (dim_time: -1) = "Không xác định".
-- Chú thích cuối dòng là NGUỒN DUY NHẤT của từ điển dữ liệu: etl/tu_dien.py đọc chúng, ghi vào COMMENT ON COLUMN
-- và sinh docs/TU_DIEN_DU_LIEU.md. Thiếu chú thích thì kiểm thử báo lỗi.
-- =====================================================================

-- ============================ BẢNG CHIỀU =============================
-- Lịch ngày. MIMIC dời ngày riêng cho từng bệnh nhân: KHÔNG phân tích theo tháng, quý, năm, thứ.
CREATE TABLE dw.dim_date (
  date_key       INT PRIMARY KEY,          -- Khoá ngày dạng yyyymmdd
  full_date      DATE NOT NULL UNIQUE,     -- Ngày (đã dời), chỉ dùng để tính khoảng cách
  year_month     CHAR(7) NOT NULL          -- 'YYYY-MM' (đã dời), chỉ dùng kỹ thuật
);

-- Giờ trong ngày. Giờ được bảo toàn khi dời ngày nên phân tích được.
CREATE TABLE dw.dim_time (
  time_key       SMALLINT PRIMARY KEY,     -- Giờ 0–23; -1 = không có mốc giờ
  hour_label     VARCHAR(12) NOT NULL,     -- Nhãn khung giờ, ví dụ '07:00–07:59'
  day_part       VARCHAR(12) NOT NULL,     -- Buổi: Đêm (0–5h) | Sáng (6–11h) | Chiều (12–17h) | Tối (18–23h)
  nursing_shift  VARCHAR(20) NOT NULL      -- Ca trực: Ca 1 (07–15) | Ca 2 (15–23) | Ca 3 (23–07)
);

-- Bệnh nhân (SCD loại 1: giữ giá trị của lần nhập viện gần nhất).
CREATE TABLE dw.dim_patient (
  patient_key       INT PRIMARY KEY,       -- Khoá bệnh nhân
  subject_id        BIGINT UNIQUE,         -- Mã bệnh nhân của MIMIC (đã khử định danh)
  gender_label      VARCHAR(15) NOT NULL,  -- Giới tính: Nam | Nữ
  anchor_age        SMALLINT,              -- Tuổi ở năm mốc
  is_age_capped     BOOLEAN,               -- TRUE nếu tuổi thật > 89 (MIMIC gộp về 91)
  anchor_year_group VARCHAR(15) NOT NULL,  -- Giai đoạn năm thật: 2011 - 2013 | 2014 - 2016
  race_group        VARCHAR(20) NOT NULL,  -- Nhóm chủng tộc (lần gần nhất có ghi nhận)
  marital_status    VARCHAR(20) NOT NULL,  -- Tình trạng hôn nhân (lần gần nhất)
  dod               DATE                   -- Ngày tử vong (đã dời); NULL = không ghi nhận
);

CREATE TABLE dw.dim_age_group (
  age_group_key  SMALLINT PRIMARY KEY,     -- Khoá nhóm tuổi
  age_band       VARCHAR(15) NOT NULL,     -- Nhóm tuổi: 18–39 | 40–59 | 60–74 | 75–89 | ≥90
  age_from       SMALLINT,                 -- Cận dưới (tuổi)
  age_to         SMALLINT                  -- Cận trên (tuổi)
);

CREATE TABLE dw.dim_admission_type (
  admission_type_key INT PRIMARY KEY,      -- Khoá loại nhập viện
  admission_type     VARCHAR(40) NOT NULL UNIQUE, -- Tên gốc trong MIMIC
  admission_type_vn  VARCHAR(60) NOT NULL, -- Loại nhập viện (tên tiếng Việt)
  admission_group    VARCHAR(30) NOT NULL, -- Nhóm: Cấp cứu | Khẩn | Theo kế hoạch | Theo dõi rồi nhập viện | Chỉ theo dõi
  encounter_class    VARCHAR(12) NOT NULL, -- INPATIENT (nằm viện) | OBSERVATION (chỉ theo dõi)
  is_planned         BOOLEAN NOT NULL      -- TRUE nếu nhập viện theo hẹn
);

-- Nơi đến và nơi ra viện dùng chung một bảng (role-playing), phân biệt bằng location_role.
CREATE TABLE dw.dim_location (
  location_key    INT PRIMARY KEY,         -- Khoá địa điểm
  location_role   VARCHAR(10) NOT NULL,    -- ADMISSION (nơi đến) | DISCHARGE (nơi ra viện)
  location_name   VARCHAR(60) NOT NULL,    -- Tên gốc trong MIMIC
  location_group  VARCHAR(40) NOT NULL,    -- Nhóm địa điểm bằng tiếng Việt
  UNIQUE (location_role, location_name)
);

CREATE TABLE dw.dim_insurance (
  insurance_key  INT PRIMARY KEY,          -- Khoá bảo hiểm
  insurance      VARCHAR(20) NOT NULL UNIQUE, -- Medicare | Medicaid | Other
  payer_type     VARCHAR(20) NOT NULL      -- Nhóm chi trả: Công | Khác
);

CREATE TABLE dw.dim_careunit (
  careunit_key   INT PRIMARY KEY,          -- Khoá đơn vị điều trị
  careunit_name  VARCHAR(80) NOT NULL UNIQUE, -- Tên đơn vị trong MIMIC
  unit_type      VARCHAR(30) NOT NULL,     -- Loại đơn vị: ICU | Step-down | Khoa nội | Khoa ngoại | Cấp cứu…
  care_level     VARCHAR(30) NOT NULL,     -- Mức chăm sóc (6 mức)
  is_icu         BOOLEAN NOT NULL          -- TRUE nếu là đơn vị hồi sức tích cực
);

CREATE TABLE dw.dim_service (
  service_key    INT PRIMARY KEY,          -- Khoá khoa điều trị
  service_code   VARCHAR(10) NOT NULL UNIQUE, -- Mã khoa của MIMIC
  service_name   VARCHAR(60) NOT NULL,     -- Tên khoa
  service_group  VARCHAR(30) NOT NULL      -- Nhóm khoa: Nội khoa | Ngoại khoa | Sản phụ khoa…
);

-- Chỉ nạp mã có phát sinh (bản bài tập nạp cả từ điển 109.775 mã trong khi chỉ dùng 1.474).
CREATE TABLE dw.dim_diagnosis (
  diagnosis_key  INT PRIMARY KEY,          -- Khoá chẩn đoán
  icd_code       VARCHAR(10) NOT NULL,     -- Mã ICD gốc
  icd_version    SMALLINT NOT NULL,        -- Phiên bản 9 | 10
  long_title     TEXT NOT NULL,            -- Tên chẩn đoán (tiếng Anh)
  icd10_code     VARCHAR(10),              -- Mã ICD-10 quy đổi (GEM của CMS); NULL nếu không quy đổi được
  icd10_category VARCHAR(5) NOT NULL,      -- Nhóm ICD-10 (3 ký tự) dùng chung cho cả hai phiên bản
  category_name  TEXT NOT NULL,            -- Tên nhóm bệnh
  chapter_name   VARCHAR(60) NOT NULL,     -- Chương bệnh đã hài hoà ICD-9 và ICD-10
  is_status_code BOOLEAN NOT NULL,         -- TRUE nếu là mã tình trạng/tiền sử/nguyên nhân ngoài (Z, V–Y), không phải bệnh
  UNIQUE (icd_code, icd_version)
);

CREATE TABLE dw.dim_drug (
  drug_key       INT PRIMARY KEY,          -- Khoá thuốc
  drug_std       VARCHAR(200) NOT NULL UNIQUE, -- Tên đã chuẩn hoá (chữ thường, gộp khoảng trắng)
  drug_name      VARCHAR(200) NOT NULL,    -- Cách viết phổ biến nhất trong nguồn
  ingredient     VARCHAR(60) NOT NULL,     -- Hoạt chất
  atc_code       VARCHAR(7) NOT NULL,      -- Mã ATC của WHO
  drug_class     VARCHAR(60) NOT NULL,     -- Nhóm thuốc theo ATC bậc 1 (dịch truyền tách riêng)
  is_diluent     BOOLEAN NOT NULL          -- TRUE nếu là dung môi, dụng cụ, tráng đường truyền
);

CREATE TABLE dw.dim_route (
  route_key      INT PRIMARY KEY,          -- Khoá đường dùng
  route_code     VARCHAR(20) NOT NULL UNIQUE, -- Mã đường dùng gốc
  route_group    VARCHAR(40) NOT NULL      -- Nhóm đường dùng
);

CREATE TABLE dw.dim_lab_item (
  lab_item_key   INT PRIMARY KEY,          -- Khoá mục xét nghiệm
  itemid         INT NOT NULL UNIQUE,      -- Mã xét nghiệm của MIMIC
  label          VARCHAR(100) NOT NULL,    -- Tên xét nghiệm (tiếng Anh)
  fluid          VARCHAR(40) NOT NULL,     -- Loại bệnh phẩm
  category       VARCHAR(20) NOT NULL      -- Hematology | Chemistry | Blood Gas
);

-- ============================ BẢNG SỰ KIỆN ===========================
-- 1) Lượt nhập viện – 1 dòng / hadm_id (gồm cả lượt chỉ theo dõi, phân biệt bằng encounter_class)
CREATE TABLE dw.fact_admission (
  hadm_id               BIGINT PRIMARY KEY,                             -- Mã lượt nhập viện (khoá suy biến)
  episode_id            BIGINT NOT NULL,                                -- Mã đợt điều trị (nối sang fact_episode)
  patient_key           INT NOT NULL REFERENCES dw.dim_patient,         -- Bệnh nhân
  admit_date_key        INT NOT NULL REFERENCES dw.dim_date,            -- Ngày nhập viện
  disch_date_key        INT NOT NULL REFERENCES dw.dim_date,            -- Ngày ra viện
  admit_time_key        SMALLINT NOT NULL REFERENCES dw.dim_time,       -- Giờ làm thủ tục nhập viện
  ed_arrival_time_key   SMALLINT NOT NULL REFERENCES dw.dim_time,       -- Giờ đến khoa cấp cứu (-1 nếu không qua cấp cứu)
  admission_type_key    INT NOT NULL REFERENCES dw.dim_admission_type,  -- Loại nhập viện
  admit_location_key    INT NOT NULL REFERENCES dw.dim_location,        -- Nơi đến
  disch_location_key    INT NOT NULL REFERENCES dw.dim_location,        -- Nơi ra viện
  insurance_key         INT NOT NULL REFERENCES dw.dim_insurance,       -- Bảo hiểm tại lượt này
  age_group_key         SMALLINT NOT NULL REFERENCES dw.dim_age_group,  -- Nhóm tuổi lúc nhập viện
  primary_diagnosis_key INT NOT NULL REFERENCES dw.dim_diagnosis,       -- Chẩn đoán chính (seq_num = 1)
  first_service_key     INT NOT NULL REFERENCES dw.dim_service,         -- Khoa điều trị đầu tiên
  encounter_class       VARCHAR(12) NOT NULL,                           -- INPATIENT | OBSERVATION
  admit_ts              TIMESTAMP NOT NULL,                             -- Thời điểm nhập viện
  disch_ts              TIMESTAMP NOT NULL,                             -- Thời điểm ra viện hoặc tử vong
  ed_arrival_ts         TIMESTAMP,                                      -- Thời điểm đến khoa cấp cứu
  admission_seq         SMALLINT NOT NULL,                              -- Lượt thứ mấy của bệnh nhân
  age_at_admit          SMALLINT NOT NULL,                              -- Tuổi lúc nhập viện
  los_days              NUMERIC(7,2) NOT NULL,                          -- Số ngày nằm viện
  ed_wait_hours         NUMERIC(7,2),                                   -- Giờ từ lúc đến cấp cứu tới lúc nhập viện (NULL nếu mốc sai thứ tự)
  ed_boarding_hours     NUMERIC(7,2),                                   -- Giờ nằm chờ ở cấp cứu sau khi đã nhập viện (NULL nếu mốc sai thứ tự)
  ed_los_hours          NUMERIC(7,2),                                   -- Tổng giờ ở khoa cấp cứu
  apr_severity          SMALLINT,                                       -- Mức độ nặng APR-DRG 1–4, chỉ biết SAU khi ra viện
  apr_mortality_risk    SMALLINT,                                       -- Nguy cơ tử vong APR-DRG 1–4, chỉ biết SAU khi ra viện
  n_diagnoses           SMALLINT NOT NULL,                              -- Số chẩn đoán
  n_icu_stays           SMALLINT NOT NULL,                              -- Số đợt ICU
  icu_days              NUMERIC(7,2) NOT NULL,                          -- Tổng ngày ICU
  n_drug_lines          INT NOT NULL,                                   -- Số dòng thuốc thật (không tính dung môi, dịch pha, dụng cụ)
  n_lab_tests           INT NOT NULL,                                   -- Số kết quả xét nghiệm từ lúc tiếp xúc tới lúc ra viện
  is_ed_admission       SMALLINT NOT NULL,                              -- 1 = có qua khoa cấp cứu
  is_icu_admission      SMALLINT NOT NULL,                              -- 1 = có nằm ICU
  is_in_hospital_death  SMALLINT NOT NULL                               -- 1 = tử vong trong viện
);

-- 2) Đợt điều trị – 1 dòng / đợt (các hadm_id nối tiếp ≤ 1 giờ được gộp). Nền cho chỉ số tái nhập viện và LACE.
CREATE TABLE dw.fact_episode (
  episode_id            BIGINT PRIMARY KEY,                             -- Mã đợt = hadm_id đầu tiên
  patient_key           INT NOT NULL REFERENCES dw.dim_patient,         -- Bệnh nhân
  admit_date_key        INT NOT NULL REFERENCES dw.dim_date,            -- Ngày bắt đầu đợt
  disch_date_key        INT NOT NULL REFERENCES dw.dim_date,            -- Ngày kết thúc đợt
  admission_type_key    INT NOT NULL REFERENCES dw.dim_admission_type,  -- Loại nhập viện của lượt đầu
  disch_location_key    INT NOT NULL REFERENCES dw.dim_location,        -- Nơi ra viện của lượt cuối
  age_group_key         SMALLINT NOT NULL REFERENCES dw.dim_age_group,  -- Nhóm tuổi lúc bắt đầu đợt
  n_admissions          SMALLINT NOT NULL,                              -- Số hadm_id được gộp
  admit_ts              TIMESTAMP NOT NULL,                             -- Bắt đầu đợt
  disch_ts              TIMESTAMP NOT NULL,                             -- Kết thúc đợt
  is_inpatient          SMALLINT NOT NULL,                              -- 1 = có ít nhất một lượt nằm viện thật
  is_planned            SMALLINT NOT NULL,                              -- 1 = đợt bắt đầu theo hẹn
  los_days              NUMERIC(7,2) NOT NULL,                          -- Số ngày của đợt
  is_in_hospital_death  SMALLINT NOT NULL,                              -- 1 = tử vong trong viện
  is_index              SMALLINT NOT NULL,                              -- 1 = được tính vào mẫu số tái nhập viện
  index_exclusion       VARCHAR(40),                                    -- Lý do bị loại khỏi mẫu số
  days_to_next          NUMERIC(8,2),                                   -- Số ngày tới đợt nội trú kế tiếp
  is_readmit_30d        SMALLINT,                                       -- 1 = tái nhập nội trú NGOÀI KẾ HOẠCH trong 30 ngày (NULL nếu không thuộc mẫu số)
  is_readmit_30d_any    SMALLINT,                                       -- 1 = tái nhập nội trú vì mọi lý do trong 30 ngày
  is_death_30d          SMALLINT,                                       -- 1 = tử vong trong 30 ngày sau ra viện
  prior_episodes_12m    SMALLINT NOT NULL,                              -- Số đợt nội trú trong 12 tháng trước
  ed_visits_6m          SMALLINT NOT NULL,                              -- Số lần vào cấp cứu trong 6 tháng trước (không tính lần này)
  comorbidity_points    SMALLINT NOT NULL,                              -- Điểm bệnh kèm theo trọng số của LACE
  lace_l                SMALLINT NOT NULL,                              -- LACE – L: điểm số ngày nằm viện (0–7)
  lace_a                SMALLINT NOT NULL,                              -- LACE – A: 3 nếu nhập viện cấp cứu/không hẹn
  lace_c                SMALLINT NOT NULL,                              -- LACE – C: điểm bệnh kèm (0–5)
  lace_e                SMALLINT NOT NULL,                              -- LACE – E: điểm số lần vào cấp cứu (0–4)
  lace_score            SMALLINT NOT NULL,                              -- Tổng điểm LACE (0–19)
  lace_group            VARCHAR(20) NOT NULL                            -- Thấp (0–4) | Trung bình (5–9) | Cao (≥10)
);

-- 3) Chẩn đoán – 1 dòng / mã ICD trong 1 lượt
CREATE TABLE dw.fact_diagnosis (
  hadm_id         BIGINT NOT NULL,                                      -- Mã lượt nhập viện
  seq_num         SMALLINT NOT NULL,                                    -- Thứ tự ưu tiên của chẩn đoán
  patient_key     INT NOT NULL REFERENCES dw.dim_patient,               -- Bệnh nhân
  diagnosis_key   INT NOT NULL REFERENCES dw.dim_diagnosis,             -- Chẩn đoán
  is_primary      SMALLINT NOT NULL,                                    -- 1 = chẩn đoán chính
  PRIMARY KEY (hadm_id, seq_num)
);

-- 4) Nằm tại đơn vị – 1 dòng / lần nằm tại 1 khoa
CREATE TABLE dw.fact_transfer (
  transfer_id     BIGINT PRIMARY KEY,                                   -- Mã lần chuyển
  hadm_id         BIGINT,                                               -- Mã lượt (NULL = khám cấp cứu rồi về)
  patient_key     INT NOT NULL REFERENCES dw.dim_patient,               -- Bệnh nhân
  careunit_key    INT NOT NULL REFERENCES dw.dim_careunit,              -- Đơn vị
  in_date_key     INT NOT NULL REFERENCES dw.dim_date,                  -- Ngày vào đơn vị
  in_time_key     SMALLINT NOT NULL REFERENCES dw.dim_time,             -- Giờ vào đơn vị
  in_ts           TIMESTAMP NOT NULL,                                   -- Thời điểm vào đơn vị
  out_ts          TIMESTAMP NOT NULL,                                   -- Thời điểm rời đơn vị
  eventtype       VARCHAR(10) NOT NULL,                                 -- ed | admit | transfer
  duration_hours  NUMERIC(8,2) NOT NULL                                 -- Số giờ-giường
);

-- 5) Đợt ICU – 1 dòng / stay_id
CREATE TABLE dw.fact_icu_stay (
  stay_id               BIGINT PRIMARY KEY,                             -- Mã đợt ICU
  hadm_id               BIGINT NOT NULL,                                -- Mã lượt nhập viện
  patient_key           INT NOT NULL REFERENCES dw.dim_patient,         -- Bệnh nhân
  first_careunit_key    INT NOT NULL REFERENCES dw.dim_careunit,        -- Đơn vị ICU đầu tiên
  last_careunit_key     INT NOT NULL REFERENCES dw.dim_careunit,        -- Đơn vị ICU cuối cùng
  in_date_key           INT NOT NULL REFERENCES dw.dim_date,            -- Ngày vào ICU
  in_time_key           SMALLINT NOT NULL REFERENCES dw.dim_time,       -- Giờ vào ICU
  in_ts                 TIMESTAMP NOT NULL,                             -- Thời điểm vào ICU
  out_ts                TIMESTAMP NOT NULL,                             -- Thời điểm rời ICU
  icu_stay_seq          SMALLINT NOT NULL,                              -- Đợt ICU thứ mấy trong lượt
  icu_los_days          NUMERIC(7,2) NOT NULL,                          -- Số ngày nằm ICU
  hours_admit_to_icu    NUMERIC(8,2) NOT NULL,                          -- Giờ từ nhập viện tới vào ICU
  icu_entry_group       VARCHAR(20) NOT NULL,                           -- Trong 6 giờ | 6–24 giờ | Sau 24 giờ | Vào lại ICU
  is_icu_readmission    SMALLINT NOT NULL,                              -- 1 = vào lại ICU trong cùng lượt
  is_death_in_icu       SMALLINT NOT NULL,                              -- 1 = tử vong khi đang nằm ICU
  avg_heart_rate        NUMERIC(5,1),                                   -- Nhịp tim trung bình
  avg_resp_rate         NUMERIC(5,1),                                   -- Nhịp thở trung bình
  avg_spo2              NUMERIC(5,1),                                   -- SpO2 trung bình
  avg_map               NUMERIC(5,1),                                   -- Huyết áp trung bình
  dq_outside_admission  SMALLINT NOT NULL                               -- 1 = giờ ICU lệch khỏi khoảng nhập–ra viện
);

-- 6) Kê đơn – 1 dòng / thành phần trong 1 y lệnh
CREATE TABLE dw.fact_prescription (
  rx_row_id            BIGINT PRIMARY KEY,                              -- Mã dòng thuốc
  hadm_id              BIGINT NOT NULL,                                 -- Mã lượt nhập viện
  pharmacy_id          BIGINT NOT NULL,                                 -- Mã y lệnh dược (lặp khi có nhiều thành phần)
  patient_key          INT NOT NULL REFERENCES dw.dim_patient,          -- Bệnh nhân
  drug_key             INT NOT NULL REFERENCES dw.dim_drug,             -- Thuốc
  route_key            INT NOT NULL REFERENCES dw.dim_route,            -- Đường dùng
  start_date_key       INT NOT NULL REFERENCES dw.dim_date,             -- Ngày bắt đầu
  start_time_key       SMALLINT NOT NULL REFERENCES dw.dim_time,        -- Giờ bắt đầu
  start_ts             TIMESTAMP NOT NULL,                              -- Thời điểm bắt đầu
  stop_ts              TIMESTAMP,                                       -- Thời điểm dừng (NULL nếu thiếu hoặc sớm hơn lúc bắt đầu)
  drug_type            VARCHAR(10) NOT NULL,                            -- MAIN (thuốc chính) | BASE (dịch pha) | ADDITIVE
  is_medication        SMALLINT NOT NULL,                               -- 1 = thuốc thật (MAIN/ADDITIVE và không phải dung môi)
  dose_val_min         NUMERIC,                                         -- Liều tối thiểu
  dose_val_max         NUMERIC,                                         -- Liều tối đa
  dose_unit            VARCHAR(40),                                     -- Đơn vị liều
  duration_hours       NUMERIC(9,2),                                    -- Thời lượng (NULL nếu thiếu hoặc sai mốc)
  dq_stop_before_start SMALLINT NOT NULL                                -- 1 = giờ dừng sớm hơn giờ bắt đầu
);

-- 7) Kết quả xét nghiệm – 1 dòng / labevent_id
CREATE TABLE dw.fact_lab_result (
  labevent_id      BIGINT PRIMARY KEY,                                  -- Mã kết quả
  hadm_id          BIGINT,                                              -- Mã lượt, gồm cả lượt suy ra theo thời gian
  specimen_id      BIGINT NOT NULL,                                     -- Mã mẫu bệnh phẩm
  patient_key      INT NOT NULL REFERENCES dw.dim_patient,              -- Bệnh nhân
  lab_item_key     INT NOT NULL REFERENCES dw.dim_lab_item,             -- Mục xét nghiệm
  chart_date_key   INT NOT NULL REFERENCES dw.dim_date,                 -- Ngày lấy mẫu
  chart_time_key   SMALLINT NOT NULL REFERENCES dw.dim_time,            -- Giờ lấy mẫu
  chart_ts         TIMESTAMP NOT NULL,                                  -- Thời điểm lấy mẫu
  lab_context      VARCHAR(30) NOT NULL,                                -- Nội trú | Cấp cứu trước nhập viện | Cấp cứu rồi về | Ngoại trú
  is_hadm_inferred SMALLINT NOT NULL,                                   -- 1 = nguồn để trống hadm_id, kho suy ra theo thời gian
  priority         VARCHAR(10) NOT NULL,                                -- STAT (khẩn) | ROUTINE | UNKNOWN
  valuenum         NUMERIC,                                             -- Giá trị số
  valueuom         VARCHAR(20),                                         -- Đơn vị
  ref_range_lower  NUMERIC,                                             -- Cận dưới khoảng tham chiếu
  ref_range_upper  NUMERIC,                                             -- Cận trên khoảng tham chiếu
  is_abnormal      SMALLINT                                             -- 1/0; NULL nếu không đủ dữ kiện để kết luận
);

CREATE INDEX ON dw.fact_admission (patient_key);
CREATE INDEX ON dw.fact_admission (episode_id);
CREATE INDEX ON dw.fact_episode (patient_key, admit_ts);
CREATE INDEX ON dw.fact_diagnosis (diagnosis_key);
CREATE INDEX ON dw.fact_transfer (careunit_key);
CREATE INDEX ON dw.fact_icu_stay (hadm_id);
CREATE INDEX ON dw.fact_prescription (drug_key);
CREATE INDEX ON dw.fact_prescription (hadm_id);
CREATE INDEX ON dw.fact_lab_result (lab_item_key);
CREATE INDEX ON dw.fact_lab_result (hadm_id);
