-- =====================================================================
-- 04 – DATA MART: 9 view phẳng cho Power BI, notebook phân tích và trợ lý AI
-- Mọi định nghĩa chỉ số nằm ở docs/DINH_NGHIA_CHI_SO.md; view chỉ lộ ra cột đã có định nghĩa.
-- =====================================================================

CREATE VIEW mart.dm_admission AS
SELECT f.hadm_id, f.episode_id, p.subject_id, p.gender_label, p.anchor_year_group, ag.age_band, f.age_at_admit,
       f.encounter_class, t.admission_type_vn, t.admission_group, t.is_planned,
       la.location_group AS admit_source, ld.location_group AS discharge_destination,
       ins.insurance, sv.service_name AS first_service, sv.service_group,
       NULLIF(f.ed_arrival_time_key, -1) AS ed_arrival_hour, ta.time_key AS admit_hour, ta.nursing_shift AS admit_shift,
       f.ed_wait_hours, f.ed_boarding_hours, f.ed_los_hours, f.is_ed_admission,
       f.los_days, f.is_icu_admission, f.icu_days, f.is_in_hospital_death, f.apr_severity,
       dx.category_name AS primary_diagnosis_group, dx.chapter_name AS primary_chapter,
       f.n_diagnoses, f.n_drug_lines, f.n_lab_tests
FROM dw.fact_admission f
JOIN dw.dim_patient p        ON p.patient_key = f.patient_key
JOIN dw.dim_age_group ag     ON ag.age_group_key = f.age_group_key
JOIN dw.dim_admission_type t ON t.admission_type_key = f.admission_type_key
JOIN dw.dim_location la      ON la.location_key = f.admit_location_key
JOIN dw.dim_location ld      ON ld.location_key = f.disch_location_key
JOIN dw.dim_insurance ins    ON ins.insurance_key = f.insurance_key
JOIN dw.dim_service sv       ON sv.service_key = f.first_service_key
JOIN dw.dim_time ta          ON ta.time_key = f.admit_time_key
JOIN dw.dim_diagnosis dx     ON dx.diagnosis_key = f.primary_diagnosis_key;

CREATE VIEW mart.dm_episode AS
SELECT e.episode_id, p.subject_id, p.gender_label, p.anchor_year_group, ag.age_band, t.admission_group,
       ld.location_group AS discharge_destination, e.n_admissions, e.is_inpatient, e.is_planned, e.los_days, e.is_in_hospital_death,
       e.is_index, e.index_exclusion, e.days_to_next, e.is_readmit_30d, e.is_readmit_30d_any, e.is_death_30d,
       GREATEST(e.is_readmit_30d, e.is_death_30d) AS is_readmit_or_death_30d,
       e.prior_episodes_12m, e.ed_visits_6m, e.comorbidity_points,
       e.lace_l, e.lace_a, e.lace_c, e.lace_e, e.lace_score, e.lace_group, r.nguy_co_ky_vong AS lace_expected_risk
FROM dw.fact_episode e
JOIN dw.dim_patient p        ON p.patient_key = e.patient_key
JOIN dw.dim_age_group ag     ON ag.age_group_key = e.age_group_key
JOIN dw.dim_admission_type t ON t.admission_type_key = e.admission_type_key
JOIN dw.dim_location ld      ON ld.location_key = e.disch_location_key
LEFT JOIN ref.lace_nguy_co r ON r.diem = e.lace_score;

CREATE VIEW mart.dm_diagnosis AS
SELECT d.hadm_id, d.seq_num, d.is_primary, x.icd_code, x.icd_version, x.long_title, x.icd10_category, x.category_name,
       x.chapter_name, x.is_status_code, a.encounter_class, a.is_in_hospital_death, a.los_days
FROM dw.fact_diagnosis d
JOIN dw.dim_diagnosis x   ON x.diagnosis_key = d.diagnosis_key
JOIN dw.fact_admission a  ON a.hadm_id = d.hadm_id;

CREATE VIEW mart.dm_icu_stay AS
SELECT f.stay_id, f.hadm_id, c.careunit_name AS first_careunit, c.is_icu AS is_true_icu, f.in_ts, f.out_ts, tm.time_key AS icu_in_hour, tm.nursing_shift AS icu_in_shift,
       f.icu_stay_seq, f.icu_entry_group, f.hours_admit_to_icu, f.icu_los_days, f.is_icu_readmission, f.is_death_in_icu,
       a.is_in_hospital_death, f.avg_heart_rate, f.avg_resp_rate, f.avg_spo2, f.avg_map, f.dq_outside_admission
FROM dw.fact_icu_stay f
JOIN dw.dim_careunit c   ON c.careunit_key = f.first_careunit_key
JOIN dw.dim_time tm      ON tm.time_key = f.in_time_key
JOIN dw.fact_admission a ON a.hadm_id = f.hadm_id;

CREATE VIEW mart.dm_bed_usage AS
SELECT f.transfer_id, f.hadm_id, f.eventtype, c.careunit_name, c.unit_type, c.care_level, c.is_icu,
       f.in_ts, f.out_ts, tm.time_key AS in_hour, tm.nursing_shift AS in_shift, f.duration_hours, ROUND(f.duration_hours / 24.0, 3) AS bed_days
FROM dw.fact_transfer f
JOIN dw.dim_careunit c ON c.careunit_key = f.careunit_key
JOIN dw.dim_time tm    ON tm.time_key = f.in_time_key;

CREATE VIEW mart.dm_lab AS
SELECT f.labevent_id, f.hadm_id, p.subject_id, f.specimen_id, f.lab_context, i.label, i.fluid, i.category, f.priority, f.chart_ts,
       f.chart_time_key AS chart_hour, tm.nursing_shift, f.valuenum, f.valueuom, f.ref_range_lower, f.ref_range_upper, f.is_abnormal
FROM dw.fact_lab_result f
JOIN dw.dim_lab_item i ON i.lab_item_key = f.lab_item_key
JOIN dw.dim_patient p  ON p.patient_key = f.patient_key
JOIN dw.dim_time tm    ON tm.time_key = f.chart_time_key;

CREATE VIEW mart.dm_medication AS
SELECT f.rx_row_id, f.hadm_id, f.pharmacy_id, d.drug_name, d.ingredient, d.atc_code, d.drug_class, f.is_medication, f.drug_type,
       r.route_code, r.route_group, f.dose_val_min, f.dose_val_max, f.dose_unit, f.duration_hours,
       f.start_ts, f.stop_ts, f.start_time_key AS start_hour, tm.nursing_shift AS start_shift
FROM dw.fact_prescription f
JOIN dw.dim_drug d  ON d.drug_key = f.drug_key
JOIN dw.dim_route r ON r.route_key = f.route_key
JOIN dw.dim_time tm ON tm.time_key = f.start_time_key;

CREATE VIEW mart.dm_hourly_event AS
SELECT ev.activity, ev.hadm_id, tm.time_key AS hour_of_day, tm.hour_label, tm.day_part, tm.nursing_shift
FROM (
    SELECT 'Đến cấp cứu' AS activity, hadm_id, ed_arrival_time_key AS k FROM dw.fact_admission WHERE is_ed_admission = 1
    UNION ALL SELECT 'Nhập viện', hadm_id, admit_time_key FROM dw.fact_admission
    UNION ALL SELECT 'Lấy mẫu xét nghiệm nội trú', hadm_id, MIN(chart_time_key) FROM dw.fact_lab_result
              WHERE lab_context = 'Nội trú' GROUP BY hadm_id, specimen_id          -- đếm mẫu, không đếm chỉ số trong mẫu
    UNION ALL SELECT 'Kê đơn thuốc', hadm_id, start_time_key FROM dw.fact_prescription WHERE is_medication = 1
    UNION ALL SELECT 'Vào ICU', hadm_id, in_time_key FROM dw.fact_icu_stay
    UNION ALL SELECT 'Chuyển khoa', hadm_id, in_time_key FROM dw.fact_transfer WHERE eventtype = 'transfer'
) ev
JOIN dw.dim_time tm ON tm.time_key = ev.k;

CREATE VIEW mart.dm_inpatient_day AS
SELECT e.episode_id, g.day_n, (e.admit_ts::DATE + g.day_n = e.disch_ts::DATE) AS is_last_day, e.is_in_hospital_death
FROM dw.fact_episode e
CROSS JOIN LATERAL generate_series(0, e.disch_ts::DATE - e.admit_ts::DATE) AS g(day_n)
WHERE e.is_inpatient = 1;

-- =====================================================================
-- Chú thích: nguồn cho từ điển dữ liệu, cho Power BI và cho trợ lý AI. Cột giữ nguyên tên của bảng dw thì lấy
-- chú thích của bảng dw (etl/tu_dien.py), ở đây chỉ ghi cột đổi tên hoặc cột tính thêm.
-- =====================================================================
COMMENT ON VIEW mart.dm_admission IS '1 dòng = 1 lượt nhập viện (hadm_id), gồm cả lượt chỉ theo dõi. Lọc encounter_class = ''INPATIENT'' khi nói về nằm viện.';
COMMENT ON VIEW mart.dm_episode IS '1 dòng = 1 đợt điều trị (các lượt nối tiếp trong vòng 1 giờ đã gộp). Lọc is_index = 1 khi tính tái nhập viện và LACE, lọc is_inpatient = 1 khi tính số ngày nằm.';
COMMENT ON VIEW mart.dm_diagnosis IS '1 dòng = 1 mã chẩn đoán của 1 lượt. Đếm bệnh theo category_name (đã gộp ICD-9 và ICD-10) bằng COUNT(DISTINCT hadm_id), không đếm theo icd_code.';
COMMENT ON VIEW mart.dm_icu_stay IS '1 dòng = 1 đợt nằm ICU (stay_id). Một lượt nhập viện có thể vào ICU nhiều lần.';
COMMENT ON VIEW mart.dm_bed_usage IS '1 dòng = 1 lần nằm tại 1 đơn vị. Dùng để tính ngày giường.';
COMMENT ON VIEW mart.dm_lab IS '1 dòng = 1 kết quả xét nghiệm. Lọc lab_context = ''Nội trú'' khi nói về xét nghiệm trong lúc nằm viện.';
COMMENT ON VIEW mart.dm_medication IS '1 dòng = 1 thành phần trong y lệnh thuốc. Lọc is_medication = 1 để bỏ dung môi, dịch pha, dụng cụ.';
COMMENT ON VIEW mart.dm_hourly_event IS '1 dòng = 1 sự kiện trong ngày, để so nhịp 24 giờ giữa các khâu.';
COMMENT ON VIEW mart.dm_inpatient_day IS '1 dòng = 1 đợt nằm viện × 1 ngày thứ N. Đếm dòng theo day_n để biết bao nhiêu đợt còn nằm viện.';

COMMENT ON COLUMN mart.dm_admission.admit_source            IS 'Nhóm nơi đến';
COMMENT ON COLUMN mart.dm_admission.discharge_destination   IS 'Nhóm nơi bệnh nhân về sau ra viện';
COMMENT ON COLUMN mart.dm_admission.first_service           IS 'Khoa điều trị đầu tiên';
COMMENT ON COLUMN mart.dm_admission.ed_arrival_hour         IS 'Giờ đến khoa Cấp cứu (0–23), NULL nếu không qua Cấp cứu';
COMMENT ON COLUMN mart.dm_admission.admit_hour              IS 'Giờ làm thủ tục nhập viện (0–23), không phải giờ bệnh nhân đến';
COMMENT ON COLUMN mart.dm_admission.admit_shift             IS 'Ca trực lúc làm thủ tục nhập viện';
COMMENT ON COLUMN mart.dm_admission.primary_diagnosis_group IS 'Nhóm bệnh của chẩn đoán chính (đã gộp ICD-9 và ICD-10)';
COMMENT ON COLUMN mart.dm_admission.primary_chapter         IS 'Chương bệnh của chẩn đoán chính';
COMMENT ON COLUMN mart.dm_episode.discharge_destination     IS 'Nhóm nơi bệnh nhân về khi kết thúc đợt';
COMMENT ON COLUMN mart.dm_episode.is_readmit_or_death_30d   IS '1 = tái nhập viện ngoài kế hoạch hoặc tử vong trong 30 ngày sau ra viện (NULL nếu không thuộc mẫu số)';
COMMENT ON COLUMN mart.dm_episode.lace_expected_risk        IS 'Xác suất biến cố dự kiến theo điểm LACE trong bài gốc (0–1)';
COMMENT ON COLUMN mart.dm_icu_stay.first_careunit           IS 'Đơn vị ICU đầu tiên của đợt';
COMMENT ON COLUMN mart.dm_icu_stay.is_true_icu              IS 'FALSE nếu đơn vị thật ra là chăm sóc trung gian (step-down)';
COMMENT ON COLUMN mart.dm_icu_stay.icu_in_hour              IS 'Giờ vào ICU (0–23)';
COMMENT ON COLUMN mart.dm_icu_stay.icu_in_shift             IS 'Ca trực lúc vào ICU';
COMMENT ON COLUMN mart.dm_bed_usage.in_hour                 IS 'Giờ vào đơn vị (0–23)';
COMMENT ON COLUMN mart.dm_bed_usage.in_shift                IS 'Ca trực lúc vào đơn vị';
COMMENT ON COLUMN mart.dm_bed_usage.bed_days                IS 'Số ngày giường = số giờ nằm / 24';
COMMENT ON COLUMN mart.dm_lab.chart_hour                    IS 'Giờ lấy mẫu (0–23)';
COMMENT ON COLUMN mart.dm_medication.start_hour             IS 'Giờ bắt đầu dùng thuốc (0–23)';
COMMENT ON COLUMN mart.dm_medication.start_shift            IS 'Ca trực lúc bắt đầu dùng thuốc';
COMMENT ON COLUMN mart.dm_hourly_event.activity             IS 'Loại sự kiện';
COMMENT ON COLUMN mart.dm_hourly_event.hour_of_day          IS 'Giờ xảy ra (0–23)';
COMMENT ON COLUMN mart.dm_inpatient_day.day_n               IS 'Ngày thứ N của đợt, ngày 0 là ngày nhập viện (theo ngày lịch)';
COMMENT ON COLUMN mart.dm_inpatient_day.is_last_day         IS 'TRUE = ngày ra viện hoặc tử vong';
