-- =====================================================================
-- 05 – KIỂM ĐỊNH CHẤT LƯỢNG trước khi công bố
-- Mỗi dòng: mã quy tắc | mức | bảng | mô tả | số bản ghi vi phạm
--   CHẶN     : có vi phạm thì không công bố bản mới, bản cũ vẫn chạy
--   CẢNH BÁO : đã xử lý bằng gắn cờ/đặt nhãn, ghi lại để theo dõi xu hướng
--   THÔNG TIN: đặc điểm của dữ liệu, không phải lỗi
-- =====================================================================
-- CHẶN: toàn vẹn và logic
SELECT 'ADM_RA_TRUOC_VAO' AS ma, 'CHẶN' AS muc, 'stg_admissions' AS bang, 'Ra viện sớm hơn nhập viện' AS mo_ta,
       (SELECT COUNT(*) FROM stg.stg_admissions WHERE dischtime_eff < admittime) AS so_vi_pham
UNION ALL SELECT 'ADM_TU_VONG_LECH', 'CHẶN', 'stg_admissions', 'Cờ tử vong không khớp giờ tử vong',
       (SELECT COUNT(*) FROM stg.stg_admissions WHERE (hospital_expire_flag = 1) <> (deathtime IS NOT NULL))
UNION ALL SELECT 'ADM_CHONG_LAN', 'CHẶN', 'stg_admissions', 'Hai lượt nhập viện của một bệnh nhân chồng lên nhau',
       (SELECT COUNT(*) FROM stg.stg_admissions a JOIN stg.stg_admissions b ON a.subject_id = b.subject_id AND a.hadm_id <> b.hadm_id
         AND a.admittime < b.admittime AND a.dischtime_eff > b.admittime)
UNION ALL SELECT 'ADM_LOAI_LA', 'CHẶN', 'fact_admission', 'Loại nhập viện chưa có trong danh mục',
       (SELECT COUNT(*) FROM dw.fact_admission WHERE admission_type_key = 0)
UNION ALL SELECT 'DX_NGOAI_TU_DIEN', 'CHẶN', 'stg_diagnoses_icd', 'Mã chẩn đoán không có trong từ điển ICD',
       (SELECT COUNT(*) FROM stg.stg_diagnoses_icd d LEFT JOIN stg.stg_d_icd_diagnoses x USING (icd_code, icd_version) WHERE x.icd_code IS NULL)
UNION ALL SELECT 'KHOA_BENH_NHAN_0', 'CHẶN', 'mọi bảng sự kiện', 'Dòng sự kiện không tìm thấy bệnh nhân',
       (SELECT COUNT(*) FROM dw.fact_admission WHERE patient_key = 0) + (SELECT COUNT(*) FROM dw.fact_episode WHERE patient_key = 0)
     + (SELECT COUNT(*) FROM dw.fact_transfer WHERE patient_key = 0) + (SELECT COUNT(*) FROM dw.fact_icu_stay WHERE patient_key = 0)
     + (SELECT COUNT(*) FROM dw.fact_prescription WHERE patient_key = 0) + (SELECT COUNT(*) FROM dw.fact_lab_result WHERE patient_key = 0)
UNION ALL SELECT 'DOI_SOAT_ODS', 'CHẶN', 'ods', 'Số dòng trong bảng ODS khác số bản ghi trong tệp nguồn',
       (SELECT COALESCE(SUM(ABS(source_rows - loaded_rows)), 0) FROM ods.load_log)
UNION ALL SELECT 'DOI_SOAT_NHAP_VIEN', 'CHẶN', 'fact_admission', 'Lệch số dòng ODS và kho',
       ABS((SELECT COUNT(*) FROM ods.hosp_admissions) - (SELECT COUNT(*) FROM dw.fact_admission))
UNION ALL SELECT 'DOI_SOAT_DOT', 'CHẶN', 'fact_episode', 'Tổng số lượt trong các đợt khác tổng số lượt nhập viện',
       ABS((SELECT SUM(n_admissions) FROM dw.fact_episode) - (SELECT COUNT(*) FROM dw.fact_admission))
UNION ALL SELECT 'DOI_SOAT_CHAN_DOAN', 'CHẶN', 'fact_diagnosis', 'Lệch số dòng ODS và kho',
       ABS((SELECT COUNT(*) FROM ods.hosp_diagnoses_icd) - (SELECT COUNT(*) FROM dw.fact_diagnosis))
UNION ALL SELECT 'DOI_SOAT_CHUYEN_KHOA', 'CHẶN', 'fact_transfer', 'Lệch số dòng ODS (trừ dòng mốc discharge) và kho',
       ABS((SELECT COUNT(*) FROM ods.hosp_transfers WHERE LOWER(TRIM(eventtype)) <> 'discharge') - (SELECT COUNT(*) FROM dw.fact_transfer))
UNION ALL SELECT 'DOI_SOAT_ICU', 'CHẶN', 'fact_icu_stay', 'Lệch số dòng ODS và kho',
       ABS((SELECT COUNT(*) FROM ods.icu_icustays) - (SELECT COUNT(*) FROM dw.fact_icu_stay))
UNION ALL SELECT 'DOI_SOAT_THUOC', 'CHẶN', 'fact_prescription', 'Lệch số dòng ODS và kho',
       ABS((SELECT COUNT(*) FROM ods.hosp_prescriptions) - (SELECT COUNT(*) FROM dw.fact_prescription))
UNION ALL SELECT 'DOI_SOAT_XET_NGHIEM', 'CHẶN', 'fact_lab_result', 'Lệch số dòng ODS và kho',
       ABS((SELECT COUNT(*) FROM ods.hosp_labevents) - (SELECT COUNT(*) FROM dw.fact_lab_result))
UNION ALL SELECT 'LACE_NGOAI_KHOANG', 'CHẶN', 'fact_episode', 'Điểm LACE ngoài khoảng 0–19',
       (SELECT COUNT(*) FROM dw.fact_episode WHERE lace_score NOT BETWEEN 0 AND 19)
-- CẢNH BÁO: đã xử lý nhưng cần theo dõi
UNION ALL SELECT 'ADM_THIEU_NOI_RA', 'CẢNH BÁO', 'stg_admissions', 'Lượt NẰM VIỆN thiếu nơi ra viện (đặt UNKNOWN)',
       (SELECT COUNT(*) FROM stg.stg_admissions WHERE discharge_location = 'UNKNOWN')
UNION ALL SELECT 'ADM_GIO_TU_VONG', 'CẢNH BÁO', 'stg_admissions', 'Giờ ra viện sớm hơn giờ tử vong (dùng giờ tử vong)',
       (SELECT COUNT(*) FROM stg.stg_admissions WHERE deathtime > dischtime)
UNION ALL SELECT 'ED_MOC_SAI_THU_TU', 'CẢNH BÁO', 'stg_admissions', 'Mốc cấp cứu sai thứ tự (không tính thời gian chờ)',
       (SELECT COUNT(*) FROM stg.stg_admissions WHERE dq_ed_order)
UNION ALL SELECT 'ICU_LECH_GIO', 'CẢNH BÁO', 'stg_icustays', 'Giờ ICU lệch ngoài khoảng nhập–ra viện',
       (SELECT COUNT(*) FROM stg.stg_icustays WHERE dq_outside_admission)
UNION ALL SELECT 'THUOC_DUNG_TRUOC', 'CẢNH BÁO', 'stg_prescriptions', 'Giờ dừng thuốc sớm hơn giờ bắt đầu (thời lượng = NULL)',
       (SELECT COUNT(*) FROM stg.stg_prescriptions WHERE dq_stop_before_start)
UNION ALL SELECT 'THUOC_CHUA_ATC', 'CẢNH BÁO', 'dim_drug', 'Tên thuốc chưa ánh xạ sang ATC',
       (SELECT COUNT(*) FROM dw.dim_drug WHERE drug_key > 0 AND atc_code = 'N/A')
UNION ALL SELECT 'ICD9_CHUA_QUY_DOI', 'CẢNH BÁO', 'dim_diagnosis', 'Mã ICD-9 chưa quy đổi được sang ICD-10',
       (SELECT COUNT(*) FROM dw.dim_diagnosis WHERE diagnosis_key > 0 AND icd10_code IS NULL)
UNION ALL SELECT 'DUONG_DUNG_THIEU', 'CẢNH BÁO', 'stg_prescriptions', 'Thiếu đường dùng thuốc (đặt UNKNOWN)',
       (SELECT COUNT(*) FROM stg.stg_prescriptions WHERE route = 'UNKNOWN')
-- THÔNG TIN: đặc điểm nguồn cần biết khi đọc số
UNION ALL SELECT 'ADM_CHI_THEO_DOI', 'THÔNG TIN', 'stg_admissions', 'Lượt chỉ theo dõi, không phải nằm viện',
       (SELECT COUNT(*) FROM stg.stg_admissions WHERE encounter_class = 'OBSERVATION')
UNION ALL SELECT 'ADM_NOI_TIEP', 'THÔNG TIN', 'stg_episode_map', 'Lượt nối tiếp lượt trước ≤ 1 giờ, được gộp vào cùng đợt',
       (SELECT COUNT(*) FROM stg.stg_episode_map WHERE seq_in_episode > 1)
UNION ALL SELECT 'XN_SUY_RA_LUOT', 'THÔNG TIN', 'stg_labevents', 'Xét nghiệm trống hadm_id được gán lượt theo thời gian',
       (SELECT COUNT(*) FROM stg.stg_labevents WHERE is_hadm_inferred)
UNION ALL SELECT 'XN_NGOAI_TRU', 'THÔNG TIN', 'stg_labevents', 'Xét nghiệm ngoại trú thật (ngoài mọi lần tới viện)',
       (SELECT COUNT(*) FROM stg.stg_labevents WHERE lab_context = 'Ngoại trú')
UNION ALL SELECT 'XN_KHONG_KET_LUAN', 'THÔNG TIN', 'stg_labevents', 'Xét nghiệm không đủ dữ kiện để kết luận bất thường',
       (SELECT COUNT(*) FROM stg.stg_labevents WHERE is_abnormal IS NULL)
UNION ALL SELECT 'BN_TUOI_GOP', 'THÔNG TIN', 'stg_patients', 'Bệnh nhân bị MIMIC gộp tuổi (> 89)',
       (SELECT COUNT(*) FROM stg.stg_patients WHERE is_age_capped)
ORDER BY 2, 1;
