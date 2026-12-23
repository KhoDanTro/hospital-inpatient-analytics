-- =====================================================================
-- 03 – NẠP KHO: stg -> dw. Mọi phép tra khoá dùng LEFT JOIN + khoá 0, nên thiếu danh mục
-- thì dòng sự kiện rơi vào "Không xác định" chứ không biến mất.
-- Khoá thay thế sinh bằng ROW_NUMBER theo khoá tự nhiên: chạy lại ra đúng khoá cũ.
-- =====================================================================

-- ============================ BẢNG CHIỀU =============================
INSERT INTO dw.dim_date
SELECT TO_CHAR(d, 'YYYYMMDD')::INT, d::DATE, TO_CHAR(d, 'YYYY-MM')
FROM (SELECT MIN(x)::DATE AS lo, MAX(x)::DATE AS hi FROM (
        SELECT LEAST(admittime, first_contact_time) AS x FROM stg.stg_admissions
        UNION ALL SELECT dischtime_eff FROM stg.stg_admissions
        UNION ALL SELECT intime FROM stg.stg_transfers
        UNION ALL SELECT intime FROM stg.stg_icustays
        UNION ALL SELECT starttime FROM stg.stg_prescriptions
        UNION ALL SELECT charttime FROM stg.stg_labevents) m) r,
     LATERAL generate_series(lo, hi, INTERVAL '1 day') AS d;

INSERT INTO dw.dim_time
SELECT h, LPAD(h::TEXT, 2, '0') || ':00–' || LPAD(h::TEXT, 2, '0') || ':59',
       CASE WHEN h < 6 THEN 'Đêm' WHEN h < 12 THEN 'Sáng' WHEN h < 18 THEN 'Chiều' ELSE 'Tối' END,
       CASE WHEN h BETWEEN 7 AND 14 THEN 'Ca 1 (07–15)' WHEN h BETWEEN 15 AND 22 THEN 'Ca 2 (15–23)' ELSE 'Ca 3 (23–07)' END
FROM generate_series(0, 23) AS h
UNION ALL SELECT -1, 'Không có', 'Không có', 'Không có';

INSERT INTO dw.dim_patient
SELECT 0, NULL::BIGINT, 'Không xác định', NULL::SMALLINT, NULL::BOOLEAN, 'Không xác định', 'UNKNOWN', 'UNKNOWN', NULL::DATE
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY p.subject_id), p.subject_id, CASE p.gender WHEN 'M' THEN 'Nam' WHEN 'F' THEN 'Nữ' ELSE 'Không xác định' END,
       p.anchor_age, p.is_age_capped, p.anchor_year_group,
       COALESCE(rk.race_group, 'UNKNOWN'), COALESCE(ms.marital_status, 'UNKNOWN'), p.dod
FROM stg.stg_patients p
LEFT JOIN LATERAL (SELECT race_group FROM stg.stg_admissions a WHERE a.subject_id = p.subject_id AND race_group <> 'UNKNOWN'
                   ORDER BY admittime DESC LIMIT 1) rk ON TRUE
LEFT JOIN LATERAL (SELECT marital_status FROM stg.stg_admissions a WHERE a.subject_id = p.subject_id
                   ORDER BY admittime DESC LIMIT 1) ms ON TRUE;

INSERT INTO dw.dim_age_group VALUES
 (0, 'Không xác định', NULL, NULL), (1, '18–39', 18, 39), (2, '40–59', 40, 59), (3, '60–74', 60, 74), (4, '75–89', 75, 89), (5, '≥90', 90, 150);

INSERT INTO dw.dim_admission_type
SELECT ROW_NUMBER() OVER (ORDER BY ord) - 1, t, vn, grp, cls, planned FROM (VALUES
 (0, 'UNKNOWN',                     'Không xác định',                   'Không xác định',         'INPATIENT',   FALSE),
 (1, 'EW EMER.',                    'Cấp cứu qua khoa Cấp cứu',         'Cấp cứu',                'INPATIENT',   FALSE),
 (2, 'DIRECT EMER.',                'Cấp cứu nhập thẳng',               'Cấp cứu',                'INPATIENT',   FALSE),
 (3, 'URGENT',                      'Khẩn',                             'Khẩn',                   'INPATIENT',   FALSE),
 (4, 'ELECTIVE',                    'Theo hẹn',                         'Theo kế hoạch',          'INPATIENT',   TRUE),
 (5, 'SURGICAL SAME DAY ADMISSION', 'Mổ và nhập viện trong ngày',       'Theo kế hoạch',          'INPATIENT',   TRUE),
 (6, 'OBSERVATION ADMIT',           'Theo dõi rồi chuyển nằm viện',     'Theo dõi rồi nhập viện', 'INPATIENT',   FALSE),
 (7, 'EU OBSERVATION',              'Theo dõi tại khoa Cấp cứu',        'Chỉ theo dõi',           'OBSERVATION', FALSE),
 (8, 'DIRECT OBSERVATION',          'Theo dõi nhập thẳng',              'Chỉ theo dõi',           'OBSERVATION', FALSE),
 (9, 'AMBULATORY OBSERVATION',      'Theo dõi ngoại trú',               'Chỉ theo dõi',           'OBSERVATION', FALSE)
) v(ord, t, vn, grp, cls, planned);

INSERT INTO dw.dim_location
SELECT 0, 'N/A', 'UNKNOWN', 'Không xác định'
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY role, l), role, l, grp FROM (
  SELECT 'ADMISSION' AS role, l,
         CASE WHEN l IN ('EMERGENCY ROOM', 'WALK-IN/SELF REFERRAL')  THEN 'Cấp cứu / tự đến'
              WHEN l IN ('PHYSICIAN REFERRAL', 'CLINIC REFERRAL')    THEN 'Được giới thiệu'
              WHEN l LIKE 'TRANSFER FROM%'                           THEN 'Chuyển từ cơ sở khác'
              WHEN l LIKE 'INTERNAL TRANSFER%'                       THEN 'Chuyển nội bộ'
              WHEN l IN ('PROCEDURE SITE', 'PACU')                   THEN 'Phòng thủ thuật / hồi tỉnh'
              ELSE 'Không xác định' END AS grp
  FROM (SELECT DISTINCT admission_location AS l FROM stg.stg_admissions) s
  UNION ALL
  SELECT 'DISCHARGE', l,
         CASE WHEN l = 'HOME'                                        THEN 'Về nhà'
              WHEN l = 'HOME HEALTH CARE'                            THEN 'Về nhà có chăm sóc y tế'
              WHEN l IN ('SKILLED NURSING FACILITY', 'REHAB', 'CHRONIC/LONG TERM ACUTE CARE', 'ASSISTED LIVING',
                         'OTHER FACILITY', 'HEALTHCARE FACILITY')    THEN 'Cơ sở điều dưỡng / phục hồi'
              WHEN l = 'ACUTE HOSPITAL'                              THEN 'Bệnh viện khác'
              WHEN l = 'PSYCH FACILITY'                              THEN 'Cơ sở tâm thần'
              WHEN l = 'HOSPICE'                                     THEN 'Chăm sóc cuối đời'
              WHEN l = 'DIED'                                        THEN 'Tử vong'
              WHEN l = 'AGAINST ADVICE'                              THEN 'Tự ý ra viện'
              WHEN l = 'NOT APPLICABLE (OBSERVATION)'                THEN 'Không áp dụng (theo dõi)'
              ELSE 'Không xác định' END
  FROM (SELECT DISTINCT discharge_location AS l FROM stg.stg_admissions) s) x;

INSERT INTO dw.dim_insurance
SELECT 0, 'UNKNOWN', 'Không xác định'
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY insurance), insurance, CASE WHEN insurance IN ('Medicare', 'Medicaid') THEN 'Công' ELSE 'Khác' END
FROM (SELECT DISTINCT insurance FROM stg.stg_admissions WHERE insurance <> 'UNKNOWN') s;

INSERT INTO dw.dim_careunit
SELECT 0, '(không có)', 'Không xác định', 'Không xác định', FALSE
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY u), u, ut,
       CASE WHEN ut = 'ICU' THEN 'Hồi sức tích cực' WHEN ut = 'Step-down' THEN 'Chăm sóc trung gian'
            WHEN ut IN ('Khoa nội', 'Khoa ngoại', 'Khoa tâm thần') THEN 'Nội trú thường'
            WHEN ut IN ('Cấp cứu', 'Theo dõi') THEN 'Cấp cứu & theo dõi'
            WHEN ut = 'Không xác định' THEN 'Không xác định' ELSE 'Hỗ trợ' END,
       ut = 'ICU'
FROM (SELECT u, CASE WHEN u ~ '\((MICU|SICU|MICU/SICU|CVICU|TSICU|CCU|Neuro SICU)\)$'       THEN 'ICU'
                     WHEN u ILIKE '%Intermediate%' OR u ILIKE '%Stepdown%'                 THEN 'Step-down'
                     WHEN u IN ('Emergency Department', 'Emergency Department Observation') THEN 'Cấp cứu'
                     WHEN u = 'Observation'                                                THEN 'Theo dõi'
                     WHEN u = 'PACU'                                                       THEN 'Hồi tỉnh sau mổ'
                     WHEN u = 'Discharge Lounge'                                           THEN 'Phòng chờ ra viện'
                     WHEN u IN ('Med/Surg', 'Med/Surg/Trauma', 'Med/Surg/GYN', 'Cardiac Surgery', 'Vascular',
                                'Surgery/Trauma', 'Thoracic Surgery', 'Surgery', 'Transplant') THEN 'Khoa ngoại'
                     WHEN u = 'Psychiatry'                                                 THEN 'Khoa tâm thần'
                     WHEN u = 'Unknown'                                                    THEN 'Không xác định'
                     ELSE 'Khoa nội' END AS ut
      FROM (SELECT careunit AS u FROM stg.stg_transfers UNION SELECT first_careunit FROM stg.stg_icustays
            UNION SELECT last_careunit FROM stg.stg_icustays) s) x;

INSERT INTO dw.dim_service
SELECT ROW_NUMBER() OVER (ORDER BY ord) - 1, code, name, grp FROM (VALUES
 (0, 'UNK', 'Không xác định', 'Không xác định'), (1, 'MED', 'Nội tổng quát', 'Nội khoa'), (2, 'CMED', 'Nội tim mạch', 'Nội khoa'),
 (3, 'OMED', 'Nội ung bướu', 'Nội khoa'), (4, 'NMED', 'Nội thần kinh', 'Nội khoa'), (5, 'SURG', 'Ngoại tổng quát', 'Ngoại khoa'),
 (6, 'CSURG', 'Phẫu thuật tim', 'Ngoại khoa'), (7, 'NSURG', 'Phẫu thuật thần kinh', 'Ngoại khoa'), (8, 'VSURG', 'Phẫu thuật mạch máu', 'Ngoại khoa'),
 (9, 'TSURG', 'Phẫu thuật lồng ngực', 'Ngoại khoa'), (10, 'TRAUM', 'Chấn thương', 'Ngoại khoa'), (11, 'ORTHO', 'Chấn thương chỉnh hình', 'Ngoại khoa'),
 (12, 'PSURG', 'Phẫu thuật tạo hình', 'Ngoại khoa'), (13, 'GYN', 'Phụ khoa', 'Sản phụ khoa'), (14, 'OBS', 'Sản khoa', 'Sản phụ khoa'),
 (15, 'PSYCH', 'Tâm thần', 'Tâm thần'), (16, 'NB', 'Sơ sinh', 'Sơ sinh'), (17, 'NBB', 'Trẻ sơ sinh', 'Sơ sinh'), (18, 'ENT', 'Tai mũi họng', 'Chuyên khoa lẻ'),
 (19, 'EYE', 'Mắt', 'Chuyên khoa lẻ'), (20, 'DENT', 'Răng hàm mặt', 'Chuyên khoa lẻ'), (21, 'GU', 'Tiết niệu – sinh dục', 'Chuyên khoa lẻ')
) v(ord, code, name, grp);

-- [Sửa 6] Quy đổi ICD-9 sang ICD-10 (GEM của CMS) rồi gom theo nhóm 3 ký tự, để cùng một bệnh không bị
-- tách làm hai vì khác phiên bản mã. Ví dụ 4019 (ICD-9) và I10 (ICD-10) đều là tăng huyết áp nguyên phát.
INSERT INTO dw.dim_diagnosis
WITH used AS (SELECT DISTINCT icd_code, icd_version FROM stg.stg_diagnoses_icd),
quy_doi AS (
  SELECT u.icd_code, u.icd_version, COALESCE(d.long_title, '(không có trong từ điển)') AS long_title,
         CASE WHEN u.icd_version = 10 THEN u.icd_code ELSE g.icd10_code END AS icd10_code
  FROM used u
  LEFT JOIN stg.stg_d_icd_diagnoses d ON d.icd_code = u.icd_code AND d.icd_version = u.icd_version
  LEFT JOIN ref.icd9_sang_icd10 g     ON u.icd_version = 9 AND g.icd9_code = u.icd_code
), nhom AS (
  SELECT q.*, COALESCE(LEFT(icd10_code, 3), 'N/A') AS cat FROM quy_doi q
), ten AS (                                                 -- tên nhóm chưa có tiếng Việt: lấy tên mã phổ biến nhất
  SELECT DISTINCT ON (n.cat) n.cat, n.long_title
  FROM nhom n JOIN stg.stg_diagnoses_icd d USING (icd_code, icd_version)
  GROUP BY n.cat, n.long_title ORDER BY n.cat, COUNT(*) DESC, n.long_title
)
SELECT 0, 'N/A', 0, 'Không xác định', NULL, 'N/A', 'Không xác định', 'Không xác định', FALSE
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY n.icd_version, n.icd_code), n.icd_code, n.icd_version, n.long_title, n.icd10_code, n.cat,
       CASE WHEN n.cat = 'N/A' THEN 'Chưa quy đổi được sang ICD-10' ELSE COALESCE(v.ten_nhom, t.long_title) END,
       CASE WHEN n.cat ~ '^[AB]'            THEN 'Nhiễm trùng & ký sinh trùng'
            WHEN n.cat ~ '^(C|D[0-4])'      THEN 'Khối u'
            WHEN n.cat ~ '^D[5-8]'          THEN 'Máu & miễn dịch'
            WHEN n.cat ~ '^E'               THEN 'Nội tiết, dinh dưỡng, chuyển hoá'
            WHEN n.cat ~ '^F'               THEN 'Tâm thần & hành vi'
            WHEN n.cat ~ '^[GH]'            THEN 'Thần kinh & giác quan'
            WHEN n.cat ~ '^I'               THEN 'Tuần hoàn'
            WHEN n.cat ~ '^J'               THEN 'Hô hấp'
            WHEN n.cat ~ '^K'               THEN 'Tiêu hoá'
            WHEN n.cat ~ '^L'               THEN 'Da & mô dưới da'
            WHEN n.cat ~ '^M'               THEN 'Cơ xương khớp & mô liên kết'
            WHEN n.cat ~ '^N[0-9]'          THEN 'Sinh dục – tiết niệu'
            WHEN n.cat ~ '^O'               THEN 'Thai nghén, sinh đẻ, hậu sản'
            WHEN n.cat ~ '^P'               THEN 'Bệnh lý chu sinh'
            WHEN n.cat ~ '^Q'               THEN 'Dị tật bẩm sinh'
            WHEN n.cat ~ '^R'               THEN 'Triệu chứng & dấu hiệu bất thường'
            WHEN n.cat ~ '^[ST]'            THEN 'Chấn thương & ngộ độc'
            WHEN n.cat ~ '^[VWXY]' OR n.icd_code LIKE 'E%' AND n.icd_version = 9 THEN 'Nguyên nhân bên ngoài'
            WHEN n.cat ~ '^Z'               THEN 'Yếu tố ảnh hưởng sức khoẻ'
            ELSE 'Không xác định' END,
       (n.cat ~ '^[VWXYZ]' OR n.cat = 'N/A')
FROM nhom n
LEFT JOIN ref.ten_nhom_icd10 v ON v.icd10_nhom = n.cat
LEFT JOIN ten t                ON t.cat = n.cat;

-- [Sửa 7] Nhóm thuốc theo mã ATC của WHO, thay cho quy tắc từ khoá (bản cũ xếp nystatin vào "Tim mạch"
-- vì chứa chuỗi "statin", và để 358/598 tên thuốc trong nhóm "Khác").
INSERT INTO dw.dim_drug
WITH ten AS (
  SELECT DISTINCT ON (drug_std) drug_std, drug AS drug_name
  FROM (SELECT drug_std, drug, COUNT(*) AS c FROM stg.stg_prescriptions GROUP BY 1, 2) s
  ORDER BY drug_std, c DESC, drug)
SELECT 0, '(không có)', '(không có)', 'Không xác định', 'N/A', 'Không xác định', FALSE
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY t.drug_std), t.drug_std, t.drug_name,
       COALESCE(a.hoat_chat, 'Chưa ánh xạ'), COALESCE(a.atc_code, 'N/A'),
       CASE WHEN a.atc_code IS NULL        THEN 'Chưa ánh xạ'
            WHEN a.atc_code LIKE 'B05%'    THEN 'Dịch truyền & điện giải'
            WHEN a.atc_code LIKE 'V07%'    THEN 'Dung môi, dụng cụ'
            WHEN a.atc_code LIKE 'J07%'    THEN 'Vắc-xin'
            ELSE CASE LEFT(a.atc_code, 1)
                 WHEN 'A' THEN 'Tiêu hoá & chuyển hoá'      WHEN 'B' THEN 'Máu & chống đông'
                 WHEN 'C' THEN 'Tim mạch'                   WHEN 'D' THEN 'Da liễu'
                 WHEN 'G' THEN 'Tiết niệu – sinh dục'       WHEN 'H' THEN 'Hormon toàn thân'
                 WHEN 'J' THEN 'Kháng khuẩn, kháng virus, kháng nấm' WHEN 'L' THEN 'Chống ung thư & miễn dịch'
                 WHEN 'M' THEN 'Cơ xương khớp'              WHEN 'N' THEN 'Thần kinh, giảm đau, an thần'
                 WHEN 'P' THEN 'Chống ký sinh trùng'        WHEN 'R' THEN 'Hô hấp'
                 WHEN 'S' THEN 'Mắt & tai'                  ELSE 'Khác (giải độc, cản quang…)' END END,
       COALESCE(a.la_dung_moi::BOOLEAN, FALSE)
FROM ten t LEFT JOIN ref.thuoc_atc a USING (drug_std);

INSERT INTO dw.dim_route
SELECT 0, '(không có)', 'Không xác định'
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY r), r, CASE
   WHEN r IN ('IV', 'IV DRIP', 'IV BOLUS', 'IVPCA')                                  THEN 'Tĩnh mạch'
   WHEN r IN ('PO', 'PO/NG', 'ORAL', 'NG', 'SL', 'PR')                               THEN 'Đường tiêu hoá'
   WHEN r IN ('SC', 'SUBCUT', 'IM', 'ID')                                            THEN 'Tiêm dưới da / bắp / trong da'
   WHEN r IN ('IH', 'NEB')                                                           THEN 'Hít, khí dung'
   WHEN r IN ('TP', 'TD', 'BOTH EYES', 'LEFT EYE', 'RIGHT EYE', 'OS', 'LEFT EAR', 'RIGHT EAR', 'BOTH EARS', 'NAS', 'NU', 'VG') THEN 'Tại chỗ'
   WHEN r IN ('ED', 'PERIPHNERVE')                                                   THEN 'Gây tê vùng'
   WHEN r IN ('DWELL', 'DIALYS', 'REPLACE', 'IJ')                                    THEN 'Qua catheter / lọc máu'
   ELSE 'Không xác định' END
FROM (SELECT DISTINCT route AS r FROM stg.stg_prescriptions) s;

INSERT INTO dw.dim_lab_item
SELECT 0, 0, 'Không xác định', 'Unspecified', 'Unspecified'
UNION ALL
SELECT ROW_NUMBER() OVER (ORDER BY itemid), itemid, label, fluid, category
FROM stg.stg_d_labitems WHERE itemid IN (SELECT itemid FROM stg.stg_labevents);

-- ============================ BẢNG SỰ KIỆN ===========================
-- Thuốc và xét nghiệm nạp trước vì fact_admission đếm từ hai bảng này
INSERT INTO dw.fact_prescription
SELECT r.rx_row_id, r.hadm_id, r.pharmacy_id, COALESCE(p.patient_key, 0), COALESCE(d.drug_key, 0), COALESCE(ro.route_key, 0),
       TO_CHAR(r.starttime, 'YYYYMMDD')::INT, EXTRACT(HOUR FROM r.starttime),
       r.starttime, CASE WHEN NOT r.dq_stop_before_start THEN r.stoptime END, r.drug_type,
       (r.drug_type <> 'BASE' AND NOT COALESCE(d.is_diluent, FALSE))::INT,
       r.dose_val_min, r.dose_val_max, r.dose_unit, r.duration_hours, r.dq_stop_before_start::INT
FROM stg.stg_prescriptions r
LEFT JOIN dw.dim_patient p ON p.subject_id = r.subject_id
LEFT JOIN dw.dim_drug d    ON d.drug_std = r.drug_std
LEFT JOIN dw.dim_route ro  ON ro.route_code = r.route;

INSERT INTO dw.fact_lab_result
SELECT l.labevent_id, l.hadm_id, l.specimen_id, COALESCE(p.patient_key, 0), COALESCE(i.lab_item_key, 0),
       TO_CHAR(l.charttime, 'YYYYMMDD')::INT, EXTRACT(HOUR FROM l.charttime), l.charttime, l.lab_context, l.is_hadm_inferred::INT,
       l.priority, l.valuenum, l.valueuom, l.ref_range_lower, l.ref_range_upper, l.is_abnormal::INT
FROM stg.stg_labevents l
LEFT JOIN dw.dim_patient p  ON p.subject_id = l.subject_id
LEFT JOIN dw.dim_lab_item i ON i.itemid = l.itemid;

INSERT INTO dw.fact_admission
WITH dx AS (SELECT hadm_id, COUNT(*) AS n FROM stg.stg_diagnoses_icd GROUP BY 1),
icu     AS (SELECT hadm_id, COUNT(*) AS n, SUM(los_days) AS d FROM stg.stg_icustays GROUP BY 1),
rx      AS (SELECT hadm_id, SUM(is_medication) AS n FROM dw.fact_prescription GROUP BY 1),
lab     AS (SELECT hadm_id, COUNT(*) AS n FROM dw.fact_lab_result WHERE hadm_id IS NOT NULL GROUP BY 1)
SELECT a.hadm_id, m.episode_id, COALESCE(p.patient_key, 0),
       TO_CHAR(a.admittime, 'YYYYMMDD')::INT, TO_CHAR(a.dischtime_eff, 'YYYYMMDD')::INT,
       EXTRACT(HOUR FROM a.admittime), COALESCE(EXTRACT(HOUR FROM a.edregtime), -1),
       COALESCE(t.admission_type_key, 0), COALESCE(la.location_key, 0), COALESCE(ld.location_key, 0), COALESCE(ins.insurance_key, 0),
       COALESCE(ag.age_group_key, 0), COALESCE(dd.diagnosis_key, 0), COALESCE(sv.service_key, 0),
       a.encounter_class, a.admittime, a.dischtime_eff, a.edregtime,
       ROW_NUMBER() OVER (PARTITION BY a.subject_id ORDER BY a.admittime, a.hadm_id),
       tuoi.age_at_admit,
       ROUND(EXTRACT(EPOCH FROM (a.dischtime_eff - a.admittime)) / 86400.0, 2),
       CASE WHEN NOT a.dq_ed_order THEN ROUND(EXTRACT(EPOCH FROM (a.admittime - a.edregtime)) / 3600.0, 2) END,
       CASE WHEN NOT a.dq_ed_order THEN ROUND(EXTRACT(EPOCH FROM (a.edouttime - a.admittime)) / 3600.0, 2) END,
       CASE WHEN a.edouttime >= a.edregtime THEN ROUND(EXTRACT(EPOCH FROM (a.edouttime - a.edregtime)) / 3600.0, 2) END,
       apr.drg_severity, apr.drg_mortality,
       COALESCE(dx.n, 0), COALESCE(icu.n, 0), COALESCE(ROUND(icu.d, 2), 0), COALESCE(rx.n, 0), COALESCE(lab.n, 0),
       (a.edregtime IS NOT NULL)::INT, (icu.n IS NOT NULL)::INT, a.hospital_expire_flag
FROM stg.stg_admissions a
JOIN stg.stg_episode_map m            ON m.hadm_id = a.hadm_id
LEFT JOIN stg.stg_patients sp         ON sp.subject_id = a.subject_id
CROSS JOIN LATERAL (SELECT COALESCE(sp.anchor_age + EXTRACT(YEAR FROM a.admittime)::INT - sp.anchor_year, -1) AS age_at_admit) tuoi
LEFT JOIN dw.dim_patient p            ON p.subject_id = a.subject_id
LEFT JOIN dw.dim_admission_type t     ON t.admission_type = a.admission_type
LEFT JOIN dw.dim_location la          ON la.location_role = 'ADMISSION' AND la.location_name = a.admission_location
LEFT JOIN dw.dim_location ld          ON ld.location_role = 'DISCHARGE' AND ld.location_name = a.discharge_location
LEFT JOIN dw.dim_insurance ins        ON ins.insurance = a.insurance
LEFT JOIN dw.dim_age_group ag         ON tuoi.age_at_admit BETWEEN ag.age_from AND ag.age_to
LEFT JOIN stg.stg_diagnoses_icd px    ON px.hadm_id = a.hadm_id AND px.seq_num = 1
LEFT JOIN dw.dim_diagnosis dd         ON dd.icd_code = px.icd_code AND dd.icd_version = px.icd_version
LEFT JOIN stg.stg_services s1         ON s1.hadm_id = a.hadm_id AND s1.service_seq = 1
LEFT JOIN dw.dim_service sv           ON sv.service_code = s1.curr_service
LEFT JOIN stg.stg_apr_drg apr         ON apr.hadm_id = a.hadm_id
LEFT JOIN dx  ON dx.hadm_id  = a.hadm_id
LEFT JOIN icu ON icu.hadm_id = a.hadm_id
LEFT JOIN rx  ON rx.hadm_id  = a.hadm_id
LEFT JOIN lab ON lab.hadm_id = a.hadm_id;

-- [Sửa 8] Tái nhập viện tính ở mức ĐỢT điều trị, phỏng theo tiêu chí của CMS (docs/DINH_NGHIA_CHI_SO.md):
--   mẫu số  = đợt nằm viện thật, ra viện còn sống, không tự ý ra viện, không chuyển sang bệnh viện cấp cứu khác;
--   tử số   = đợt nằm viện kế tiếp bắt đầu trong 30 ngày và không theo hẹn.
INSERT INTO dw.fact_episode
WITH ep AS (
  SELECT m.episode_id, MIN(a.subject_id) AS subject_id, COUNT(*) AS n_adm,
         MIN(a.admittime) AS admit_ts, MAX(a.dischtime_eff) AS disch_ts, MIN(a.first_contact_time) AS contact_ts,
         MAX((a.encounter_class = 'INPATIENT')::INT) AS is_inpatient, MAX(a.hospital_expire_flag) AS died,
         (ARRAY_AGG(a.admission_type     ORDER BY m.seq_in_episode))[1]      AS first_type,
         (ARRAY_AGG(a.is_planned         ORDER BY m.seq_in_episode))[1]      AS is_planned,
         (ARRAY_AGG(a.discharge_location ORDER BY m.seq_in_episode DESC))[1] AS last_disch
  FROM stg.stg_episode_map m JOIN stg.stg_admissions a USING (hadm_id)
  GROUP BY m.episode_id
), ke_tiep AS (                                       -- đợt nằm viện kế tiếp của cùng bệnh nhân
  SELECT episode_id, LEAD(admit_ts) OVER w AS next_ts, LEAD(is_planned) OVER w AS next_planned
  FROM ep WHERE is_inpatient = 1
  WINDOW w AS (PARTITION BY subject_id ORDER BY admit_ts, episode_id)
), benh_kem AS (                                      -- mỗi bệnh kèm tính một lần cho cả đợt
  SELECT DISTINCT m.episode_id, c.nhom, c.diem_lace
  FROM stg.stg_diagnoses_icd d
  JOIN stg.stg_episode_map m USING (hadm_id)
  JOIN ref.charlson_lace c ON c.icd_version = d.icd_version AND d.icd_code ~ c.mau
), diem_benh AS (                                     -- bệnh gan nặng thay cho gan nhẹ, di căn thay cho ung thư
  SELECT b.episode_id, SUM(b.diem_lace) AS diem
  FROM benh_kem b
  WHERE NOT (b.nhom = 'gan_nhe' AND EXISTS (SELECT 1 FROM benh_kem x WHERE x.episode_id = b.episode_id AND x.nhom = 'gan_nang'))
    AND NOT (b.nhom = 'ung_thu' AND EXISTS (SELECT 1 FROM benh_kem x WHERE x.episode_id = b.episode_id AND x.nhom = 'di_can'))
  GROUP BY b.episode_id
), tinh AS (
  SELECT e.*, k.next_ts, k.next_planned, COALESCE(b.diem, 0) AS diem_benh, sp.dod,
         EXTRACT(EPOCH FROM (e.disch_ts - e.admit_ts)) / 86400.0 AS los,
         CASE WHEN e.is_inpatient = 0                 THEN 'Chỉ theo dõi, không nằm viện'
              WHEN e.died = 1                         THEN 'Tử vong trong viện'
              WHEN e.last_disch = 'AGAINST ADVICE'    THEN 'Tự ý ra viện'
              WHEN e.last_disch = 'ACUTE HOSPITAL'    THEN 'Chuyển bệnh viện khác' END AS ly_do_loai,
         (SELECT COUNT(*) FROM ep x WHERE x.subject_id = e.subject_id AND x.is_inpatient = 1
            AND x.disch_ts <= e.admit_ts AND x.disch_ts >= e.admit_ts - INTERVAL '12 months') AS prior_12m,
         (SELECT COUNT(*) FROM stg.stg_ed_visits v WHERE v.subject_id = e.subject_id
            AND v.ed_in < e.contact_ts AND v.ed_in >= e.admit_ts - INTERVAL '6 months')       AS ed_6m,
         sp.anchor_age + EXTRACT(YEAR FROM e.admit_ts)::INT - sp.anchor_year                  AS tuoi
  FROM ep e
  LEFT JOIN ke_tiep k           ON k.episode_id = e.episode_id
  LEFT JOIN diem_benh b         ON b.episode_id = e.episode_id
  LEFT JOIN stg.stg_patients sp ON sp.subject_id = e.subject_id
), lace AS (
  SELECT t.*,
         CASE WHEN los < 1 THEN 0 WHEN los < 2 THEN 1 WHEN los < 3 THEN 2 WHEN los < 4 THEN 3
              WHEN los < 7 THEN 4 WHEN los < 14 THEN 5 ELSE 7 END            AS l,
         CASE WHEN is_planned THEN 0 ELSE 3 END                              AS a,
         CASE WHEN diem_benh >= 4 THEN 5 ELSE diem_benh END                  AS c,
         LEAST(ed_6m, 4)                                                     AS e
  FROM tinh t
)
SELECT x.episode_id, COALESCE(p.patient_key, 0), TO_CHAR(x.admit_ts, 'YYYYMMDD')::INT, TO_CHAR(x.disch_ts, 'YYYYMMDD')::INT,
       COALESCE(t.admission_type_key, 0), COALESCE(ld.location_key, 0), COALESCE(ag.age_group_key, 0),
       x.n_adm, x.admit_ts, x.disch_ts, x.is_inpatient, x.is_planned::INT, ROUND(x.los, 2), x.died,
       (x.ly_do_loai IS NULL)::INT, x.ly_do_loai,
       ROUND(EXTRACT(EPOCH FROM (x.next_ts - x.disch_ts)) / 86400.0, 2),
       CASE WHEN x.ly_do_loai IS NULL THEN COALESCE(x.next_ts <= x.disch_ts + INTERVAL '30 days' AND NOT x.next_planned, FALSE)::INT END,
       CASE WHEN x.ly_do_loai IS NULL THEN COALESCE(x.next_ts <= x.disch_ts + INTERVAL '30 days', FALSE)::INT END,
       CASE WHEN x.ly_do_loai IS NULL THEN COALESCE(x.dod <= x.disch_ts::DATE + 30, FALSE)::INT END,
       x.prior_12m, x.ed_6m, x.diem_benh, x.l, x.a, x.c, x.e, x.l + x.a + x.c + x.e,
       CASE WHEN x.l + x.a + x.c + x.e >= 10 THEN 'Cao (≥10)' WHEN x.l + x.a + x.c + x.e >= 5 THEN 'Trung bình (5–9)' ELSE 'Thấp (0–4)' END
FROM lace x
LEFT JOIN dw.dim_patient p        ON p.subject_id = x.subject_id
LEFT JOIN dw.dim_admission_type t ON t.admission_type = x.first_type
LEFT JOIN dw.dim_location ld      ON ld.location_role = 'DISCHARGE' AND ld.location_name = x.last_disch
LEFT JOIN dw.dim_age_group ag     ON x.tuoi BETWEEN ag.age_from AND ag.age_to;

INSERT INTO dw.fact_diagnosis
SELECT d.hadm_id, d.seq_num, COALESCE(p.patient_key, 0), COALESCE(x.diagnosis_key, 0), (d.seq_num = 1)::INT
FROM stg.stg_diagnoses_icd d
LEFT JOIN dw.dim_patient p   ON p.subject_id = d.subject_id
LEFT JOIN dw.dim_diagnosis x ON x.icd_code = d.icd_code AND x.icd_version = d.icd_version;

INSERT INTO dw.fact_transfer
SELECT t.transfer_id, t.hadm_id, COALESCE(p.patient_key, 0), COALESCE(c.careunit_key, 0),
       TO_CHAR(t.intime, 'YYYYMMDD')::INT, EXTRACT(HOUR FROM t.intime), t.intime, t.outtime, t.eventtype, t.duration_hours
FROM stg.stg_transfers t
LEFT JOIN dw.dim_patient p  ON p.subject_id = t.subject_id
LEFT JOIN dw.dim_careunit c ON c.careunit_name = t.careunit;

INSERT INTO dw.fact_icu_stay
SELECT i.stay_id, i.hadm_id, COALESCE(p.patient_key, 0), COALESCE(c1.careunit_key, 0), COALESCE(c2.careunit_key, 0),
       TO_CHAR(i.intime, 'YYYYMMDD')::INT, EXTRACT(HOUR FROM i.intime), i.intime, i.outtime, i.seq, ROUND(i.los_days, 2), i.gio,
       CASE WHEN i.seq > 1 THEN 'Vào lại ICU' WHEN i.gio <= 6 THEN 'Trong 6 giờ' WHEN i.gio <= 24 THEN '6–24 giờ' ELSE 'Sau 24 giờ' END,
       (i.seq > 1)::INT, COALESCE(i.deathtime BETWEEN i.intime AND i.outtime, FALSE)::INT,
       v.avg_heart_rate, v.avg_resp_rate, v.avg_spo2, v.avg_map, COALESCE(i.dq_outside_admission, FALSE)::INT
FROM (SELECT s.*, a.deathtime,
             ROW_NUMBER() OVER (PARTITION BY s.hadm_id ORDER BY s.intime, s.stay_id) AS seq,
             ROUND(EXTRACT(EPOCH FROM (s.intime - a.admittime)) / 3600.0, 2)         AS gio
      FROM stg.stg_icustays s JOIN stg.stg_admissions a USING (hadm_id)) i
LEFT JOIN dw.dim_patient p     ON p.subject_id = i.subject_id
LEFT JOIN dw.dim_careunit c1   ON c1.careunit_name = i.first_careunit
LEFT JOIN dw.dim_careunit c2   ON c2.careunit_name = i.last_careunit
LEFT JOIN stg.stg_icu_vitals v ON v.stay_id = i.stay_id;
