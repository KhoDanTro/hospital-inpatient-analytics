-- =====================================================================
-- 01 – STAGING: ods (TEXT nguyên trạng) -> stg (đúng kiểu, đã làm sạch, có cờ chất lượng)
-- Nguyên tắc: gắn cờ thay vì xoá; NULL có nghĩa thì giữ, NULL không có nghĩa thì đặt nhãn.
-- Các chỗ khác bản bài tập lớn được đánh dấu [Sửa n], giải thích ở docs/THAM_DINH.md.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Bệnh nhân
-- ---------------------------------------------------------------------
CREATE TABLE stg.stg_patients AS
SELECT  subject_id::BIGINT                       AS subject_id,
        UPPER(TRIM(gender))                      AS gender,
        anchor_age::INT                          AS anchor_age,
        anchor_year::INT                         AS anchor_year,
        TRIM(anchor_year_group)                  AS anchor_year_group,   -- mốc năm thật duy nhất còn lại
        dod::DATE                                AS dod,                 -- ngày tử vong (đã dời ngày)
        (anchor_age::INT >= 91)                  AS is_age_capped        -- MIMIC gộp mọi người > 89 tuổi về 91
FROM ods.hosp_patients;
ALTER TABLE stg.stg_patients ADD PRIMARY KEY (subject_id);

-- ---------------------------------------------------------------------
-- Lượt nhập viện (1 dòng / hadm_id)
-- ---------------------------------------------------------------------
CREATE TABLE stg.stg_admissions AS
WITH base AS (
  SELECT  hadm_id::BIGINT                        AS hadm_id,
          subject_id::BIGINT                     AS subject_id,
          admittime::TIMESTAMP                   AS admittime,
          dischtime::TIMESTAMP                   AS dischtime,
          deathtime::TIMESTAMP                   AS deathtime,
          UPPER(TRIM(admission_type))            AS admission_type,
          COALESCE(UPPER(TRIM(admission_location)), 'UNKNOWN') AS admission_location,
          UPPER(TRIM(discharge_location))        AS discharge_location_raw,
          COALESCE(TRIM(insurance), 'UNKNOWN')   AS insurance,
          CASE WHEN TRIM(language) IN ('?', '') OR language IS NULL
               THEN 'UNKNOWN' ELSE UPPER(TRIM(language)) END          AS language,
          COALESCE(UPPER(TRIM(marital_status)), 'UNKNOWN')            AS marital_status,
          COALESCE(UPPER(TRIM(race)), 'UNKNOWN') AS race,
          edregtime::TIMESTAMP                   AS edregtime,
          edouttime::TIMESTAMP                   AS edouttime,
          hospital_expire_flag::SMALLINT         AS hospital_expire_flag
  FROM ods.hosp_admissions
)
SELECT b.*,
       -- [Sửa 1] Phân biệt "nằm viện" và "theo dõi". 3 loại dưới đây lưu lại dưới 1 ngày (trung vị)
       -- và là toàn bộ các dòng thiếu discharge_location: thiếu vì không áp dụng, không phải vì ghi sót.
       CASE WHEN admission_type IN ('EU OBSERVATION', 'DIRECT OBSERVATION', 'AMBULATORY OBSERVATION')
            THEN 'OBSERVATION' ELSE 'INPATIENT' END                   AS encounter_class,
       CASE WHEN discharge_location_raw IS NOT NULL THEN discharge_location_raw
            WHEN admission_type IN ('EU OBSERVATION', 'DIRECT OBSERVATION', 'AMBULATORY OBSERVATION')
                 THEN 'NOT APPLICABLE (OBSERVATION)'
            ELSE 'UNKNOWN' END                                        AS discharge_location,
       (admission_type IN ('ELECTIVE', 'SURGICAL SAME DAY ADMISSION')) AS is_planned,
       CASE WHEN race LIKE 'WHITE%' OR race = 'PORTUGUESE'      THEN 'WHITE'
            WHEN race LIKE 'BLACK%'                             THEN 'BLACK'
            WHEN race LIKE 'HISPANIC%' OR race LIKE '%LATINO%'  THEN 'HISPANIC/LATINO'
            WHEN race LIKE 'ASIAN%'                             THEN 'ASIAN'
            WHEN race IN ('UNKNOWN', 'UNABLE TO OBTAIN', 'PATIENT DECLINED TO ANSWER') THEN 'UNKNOWN'
            ELSE 'OTHER' END                                          AS race_group,
       -- Thời điểm kết thúc: ca tử vong lấy giờ tử vong (4 ca có dischtime 00:00 trước deathtime cùng ngày)
       COALESCE(deathtime, dischtime)                                 AS dischtime_eff,
       -- Mốc bắt đầu tiếp xúc với bệnh viện: giờ vào cấp cứu nếu có, nếu không thì giờ nhập viện
       LEAST(COALESCE(edregtime, admittime), admittime)               AS first_contact_time,
       (edregtime > admittime OR edouttime < admittime)               AS dq_ed_order      -- mốc cấp cứu sai thứ tự
FROM base b;
ALTER TABLE stg.stg_admissions ADD PRIMARY KEY (hadm_id);
CREATE INDEX ON stg.stg_admissions (subject_id, admittime);

-- ---------------------------------------------------------------------
-- [Sửa 2] Đợt điều trị (episode): gộp các hadm_id nối tiếp nhau không quá 1 giờ
-- Ví dụ thật: EU OBSERVATION kết thúc 11:44, DIRECT EMER. bắt đầu 11:45 – bệnh nhân chưa hề rời viện.
-- ---------------------------------------------------------------------
CREATE TABLE stg.stg_episode_map AS
WITH prev AS (
  SELECT hadm_id, subject_id, admittime,
         LAG(dischtime_eff) OVER (PARTITION BY subject_id ORDER BY admittime, hadm_id) AS prev_out
  FROM stg.stg_admissions
), grp AS (
  SELECT *, SUM(CASE WHEN prev_out IS NULL OR admittime - prev_out > INTERVAL '1 hour' THEN 1 ELSE 0 END)
                OVER (PARTITION BY subject_id ORDER BY admittime, hadm_id) AS episode_no
  FROM prev
)
SELECT hadm_id, subject_id,
       FIRST_VALUE(hadm_id) OVER w AS episode_id,          -- mã đợt = hadm_id đầu tiên của đợt
       ROW_NUMBER() OVER w         AS seq_in_episode
FROM grp
WINDOW w AS (PARTITION BY subject_id, episode_no ORDER BY admittime, hadm_id);
ALTER TABLE stg.stg_episode_map ADD PRIMARY KEY (hadm_id);

-- ---------------------------------------------------------------------
-- Di chuyển giữa các đơn vị (bỏ dòng mốc 'discharge') và lượt cấp cứu
-- ---------------------------------------------------------------------
CREATE TABLE stg.stg_transfers AS
SELECT  transfer_id::BIGINT                AS transfer_id,
        subject_id::BIGINT                 AS subject_id,
        hadm_id::NUMERIC::BIGINT           AS hadm_id,           -- NULL hợp lệ: khám cấp cứu rồi về
        LOWER(TRIM(eventtype))             AS eventtype,
        COALESCE(TRIM(careunit), 'Unknown') AS careunit,
        intime::TIMESTAMP                  AS intime,
        outtime::TIMESTAMP                 AS outtime,
        ROUND(EXTRACT(EPOCH FROM (outtime::TIMESTAMP - intime::TIMESTAMP)) / 3600.0, 2) AS duration_hours
FROM ods.hosp_transfers
WHERE LOWER(TRIM(eventtype)) <> 'discharge';
ALTER TABLE stg.stg_transfers ADD PRIMARY KEY (transfer_id);

CREATE TABLE stg.stg_ed_visits AS          -- 1 dòng / 1 lần vào khoa cấp cứu
SELECT  MIN(transfer_id) AS ed_visit_id, subject_id, hadm_id, MIN(intime) AS ed_in, MAX(outtime) AS ed_out
FROM stg.stg_transfers
WHERE eventtype = 'ed'
GROUP BY subject_id, hadm_id, CASE WHEN hadm_id IS NULL THEN transfer_id END;
ALTER TABLE stg.stg_ed_visits ADD PRIMARY KEY (ed_visit_id);
CREATE INDEX ON stg.stg_ed_visits (subject_id, ed_in);

CREATE TABLE stg.stg_services AS
SELECT  hadm_id::BIGINT AS hadm_id, subject_id::BIGINT AS subject_id, transfertime::TIMESTAMP AS transfertime,
        UPPER(TRIM(curr_service)) AS curr_service,
        ROW_NUMBER() OVER (PARTITION BY hadm_id ORDER BY transfertime::TIMESTAMP, curr_service) AS service_seq
FROM ods.hosp_services;

-- ---------------------------------------------------------------------
-- ICU
-- ---------------------------------------------------------------------
CREATE TABLE stg.stg_icustays AS
SELECT  i.stay_id::BIGINT        AS stay_id,
        i.hadm_id::BIGINT        AS hadm_id,
        i.subject_id::BIGINT     AS subject_id,
        TRIM(i.first_careunit)   AS first_careunit,
        TRIM(i.last_careunit)    AS last_careunit,
        i.intime::TIMESTAMP      AS intime,
        i.outtime::TIMESTAMP     AS outtime,
        ROUND(i.los::NUMERIC, 4) AS los_days,
        -- Giờ ICU (MetaVision) lệch giờ nhập/ra viện (EHR): gắn cờ, không xoá
        (i.intime::TIMESTAMP < a.admittime OR i.outtime::TIMESTAMP > a.dischtime_eff) AS dq_outside_admission
FROM ods.icu_icustays i
LEFT JOIN stg.stg_admissions a ON a.hadm_id = i.hadm_id::BIGINT;
ALTER TABLE stg.stg_icustays ADD PRIMARY KEY (stay_id);

-- chartevents dạng dọc (EAV) -> 1 dòng / lượt ICU. Ngưỡng hợp lệ theo mimic-code (vitalsign.sql):
-- [Sửa 3] loại giá trị 0 (bản cũ nhận cả nhịp tim = 0, nhịp thở = 0 khi tháo cảm biến).
CREATE TABLE stg.stg_icu_vitals AS
SELECT  stay_id::BIGINT AS stay_id,
        ROUND(AVG(v) FILTER (WHERE itemid = '220045' AND v > 0 AND v < 300), 1)                AS avg_heart_rate,
        ROUND(AVG(v) FILTER (WHERE itemid = '220210' AND v > 0 AND v < 70), 1)                 AS avg_resp_rate,
        ROUND(AVG(v) FILTER (WHERE itemid = '220277' AND v > 0 AND v <= 100), 1)               AS avg_spo2,
        ROUND(AVG(v) FILTER (WHERE itemid IN ('220052', '220181') AND v > 0 AND v < 300), 1)   AS avg_map
FROM (SELECT stay_id, itemid, valuenum::NUMERIC AS v FROM ods.icu_chartevents
      WHERE itemid IN ('220045', '220210', '220277', '220052', '220181') AND valuenum IS NOT NULL) c
GROUP BY stay_id::BIGINT;

-- ---------------------------------------------------------------------
-- Chẩn đoán, từ điển ICD, mức độ nặng APR-DRG
-- ---------------------------------------------------------------------
CREATE TABLE stg.stg_d_icd_diagnoses AS
SELECT TRIM(icd_code) AS icd_code, icd_version::SMALLINT AS icd_version, TRIM(long_title) AS long_title
FROM ods.hosp_d_icd_diagnoses;
ALTER TABLE stg.stg_d_icd_diagnoses ADD PRIMARY KEY (icd_code, icd_version);   -- mã đứng một mình KHÔNG duy nhất

CREATE TABLE stg.stg_diagnoses_icd AS
SELECT  subject_id::BIGINT AS subject_id, hadm_id::BIGINT AS hadm_id, seq_num::INT AS seq_num,
        TRIM(icd_code) AS icd_code, icd_version::SMALLINT AS icd_version
FROM ods.hosp_diagnoses_icd;
ALTER TABLE stg.stg_diagnoses_icd ADD PRIMARY KEY (hadm_id, seq_num);

-- APR-DRG: mức độ nặng và nguy cơ tử vong 1–4. Gán khi mã hoá hồ sơ SAU ra viện, không dùng để "dự báo".
CREATE TABLE stg.stg_apr_drg AS
SELECT  hadm_id::BIGINT AS hadm_id, TRIM(drg_code) AS drg_code, TRIM(description) AS description,
        drg_severity::NUMERIC::SMALLINT AS drg_severity, drg_mortality::NUMERIC::SMALLINT AS drg_mortality
FROM ods.hosp_drgcodes
WHERE UPPER(TRIM(drg_type)) = 'APR';
ALTER TABLE stg.stg_apr_drg ADD PRIMARY KEY (hadm_id);

-- ---------------------------------------------------------------------
-- Kê đơn thuốc
-- ---------------------------------------------------------------------
CREATE TABLE stg.stg_prescriptions AS
SELECT  ROW_NUMBER() OVER (ORDER BY pharmacy_id::BIGINT, drug_type, drug, starttime, stoptime,
                                    dose_val_rx, route, prod_strength)   AS rx_row_id,  -- thứ tự cố định để chạy lại ra cùng khoá
        subject_id::BIGINT AS subject_id, hadm_id::BIGINT AS hadm_id, pharmacy_id::BIGINT AS pharmacy_id,
        starttime::TIMESTAMP AS starttime, stoptime::TIMESTAMP AS stoptime,
        UPPER(TRIM(drug_type)) AS drug_type,
        REGEXP_REPLACE(TRIM(drug), '\s+', ' ', 'g')           AS drug,
        LOWER(REGEXP_REPLACE(TRIM(drug), '\s+', ' ', 'g'))    AS drug_std,      -- 631 cách viết -> 598 tên
        COALESCE(UPPER(TRIM(route)), 'UNKNOWN')               AS route,
        CASE WHEN lo ~ '^\d+(\.\d+)?$' THEN lo::NUMERIC END   AS dose_val_min,  -- '1-2' -> 1 và 2; '500,000' -> 500000
        CASE WHEN COALESCE(hi, lo) ~ '^\d+(\.\d+)?$' THEN COALESCE(hi, lo)::NUMERIC END AS dose_val_max,
        CASE WHEN LOWER(TRIM(dose_unit_rx)) IN ('g', 'gm') THEN 'g' ELSE TRIM(dose_unit_rx) END AS dose_unit,
        doses_per_24_hrs::NUMERIC AS doses_per_24_hrs,
        CASE WHEN stoptime::TIMESTAMP >= starttime::TIMESTAMP
             THEN ROUND(EXTRACT(EPOCH FROM (stoptime::TIMESTAMP - starttime::TIMESTAMP)) / 3600.0, 2) END AS duration_hours,
        COALESCE(stoptime::TIMESTAMP < starttime::TIMESTAMP, FALSE) AS dq_stop_before_start
FROM (SELECT p.*, NULLIF(SPLIT_PART(REPLACE(dose_val_rx, ',', ''), '-', 1), '') AS lo,
                  NULLIF(SPLIT_PART(REPLACE(dose_val_rx, ',', ''), '-', 2), '') AS hi
      FROM ods.hosp_prescriptions p) x;
ALTER TABLE stg.stg_prescriptions ADD PRIMARY KEY (rx_row_id);

-- ---------------------------------------------------------------------
-- Xét nghiệm
-- ---------------------------------------------------------------------
CREATE TABLE stg.stg_d_labitems AS
SELECT  itemid::INT AS itemid,
        COALESCE(TRIM(label), 'Unlabeled item ' || itemid) AS label,
        CASE WHEN TRIM(fluid) IN ('Q', 'I') THEN 'Unspecified'
             WHEN TRIM(fluid) = 'Fluid'     THEN 'Other Body Fluid'
             ELSE TRIM(fluid) END AS fluid,
        TRIM(category) AS category
FROM ods.hosp_d_labitems;
ALTER TABLE stg.stg_d_labitems ADD PRIMARY KEY (itemid);

-- [Sửa 4] hadm_id rỗng KHÔNG đồng nghĩa "ngoại trú". Tài liệu MIMIC-IV khuyên tự ghép theo thời gian.
-- Một xét nghiệm được gán cho lượt nhập viện nếu lấy mẫu trong khoảng [tiếp xúc đầu tiên, ra viện].
CREATE TABLE stg.stg_labevents AS
WITH lab AS (
  SELECT  labevent_id::BIGINT AS labevent_id, subject_id::BIGINT AS subject_id,
          hadm_id::NUMERIC::BIGINT AS hadm_id_src,
          specimen_id::BIGINT AS specimen_id, itemid::INT AS itemid, charttime::TIMESTAMP AS charttime,
          NULLIF(NULLIF(TRIM(value), '___'), '') AS value_text,      -- '___' = giá trị bị ẩn danh hoá
          valuenum::NUMERIC AS valuenum, TRIM(valueuom) AS valueuom,
          ref_range_lower::NUMERIC AS ref_range_lower, ref_range_upper::NUMERIC AS ref_range_upper,
          (flag = 'abnormal') IS TRUE AS flag_abnormal,
          COALESCE(UPPER(TRIM(priority)), 'UNKNOWN') AS priority
  FROM ods.hosp_labevents
), gan AS (
  SELECT l.*, COALESCE(l.hadm_id_src, a.hadm_id) AS hadm_id,
         COALESCE(s.admittime, a.admittime)      AS admittime,
         e.ed_visit_id
  FROM lab l
  LEFT JOIN stg.stg_admissions s ON s.hadm_id = l.hadm_id_src
  LEFT JOIN LATERAL (                                   -- chỉ tìm khi nguồn để trống hadm_id
      SELECT x.hadm_id, x.admittime FROM stg.stg_admissions x
      WHERE l.hadm_id_src IS NULL AND x.subject_id = l.subject_id
        AND l.charttime BETWEEN x.first_contact_time AND x.dischtime_eff
      ORDER BY x.admittime, x.hadm_id LIMIT 1) a ON TRUE
  LEFT JOIN LATERAL (                                   -- lượt cấp cứu không nhập viện
      SELECT v.ed_visit_id FROM stg.stg_ed_visits v
      WHERE l.hadm_id_src IS NULL AND a.hadm_id IS NULL AND v.hadm_id IS NULL AND v.subject_id = l.subject_id
        AND l.charttime BETWEEN v.ed_in AND v.ed_out
      ORDER BY v.ed_in LIMIT 1) e ON TRUE
)
SELECT labevent_id, subject_id, hadm_id, specimen_id, itemid, charttime, value_text, valuenum, valueuom,
       ref_range_lower, ref_range_upper, priority,
       CASE WHEN hadm_id IS NOT NULL AND charttime >= admittime THEN 'Nội trú'
            WHEN hadm_id IS NOT NULL                            THEN 'Cấp cứu trước nhập viện'
            WHEN ed_visit_id IS NOT NULL                        THEN 'Cấp cứu rồi về'
            ELSE 'Ngoại trú' END                                         AS lab_context,
       (hadm_id_src IS NULL AND hadm_id IS NOT NULL)                     AS is_hadm_inferred,
       -- [Sửa 5] Chỉ kết luận bình thường/bất thường khi có giá trị số VÀ có khoảng tham chiếu; còn lại để NULL
       CASE WHEN valuenum IS NOT NULL AND (ref_range_lower IS NOT NULL OR ref_range_upper IS NOT NULL)
            THEN (flag_abnormal OR valuenum < ref_range_lower OR valuenum > ref_range_upper) IS TRUE END AS is_abnormal
FROM gan;
ALTER TABLE stg.stg_labevents ADD PRIMARY KEY (labevent_id);
