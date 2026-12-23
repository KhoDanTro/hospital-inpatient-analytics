"""Bảng, quan hệ và độ đo của mô hình Power BI. etl/xuat_powerbi.py đọc tệp này để sinh dashboard/mo_hinh.tmdl."""

# tên bảng trong Power BI -> câu lấy dữ liệu từ kho
BANG = {
    "fact_episode": "SELECT episode_id, patient_key, admission_type_key, disch_location_key, age_group_key, is_inpatient, is_planned, los_days, "
                    "is_in_hospital_death, is_index, is_readmit_30d, is_death_30d, prior_episodes_12m, comorbidity_points, lace_score, lace_group, "
                    "CASE WHEN lace_score >= 10 THEN 3 WHEN lace_score >= 5 THEN 2 ELSE 1 END AS lace_thu_tu FROM dw.fact_episode",
    "fact_admission": "SELECT hadm_id, patient_key, admission_type_key, disch_location_key, age_group_key, admit_time_key, ed_arrival_time_key, encounter_class, "
                      "is_ed_admission, is_icu_admission, los_days, ed_wait_hours, ed_boarding_hours, ed_los_hours, is_in_hospital_death FROM dw.fact_admission",
    "xet_nghiem_lap_lai": None,                       # kết quả của phan_tich/cau_hoi_4_xet_nghiem_lap_lai.sql
    "dim_patient": "SELECT patient_key, subject_id, gender_label, anchor_year_group FROM dw.dim_patient WHERE patient_key > 0",
    "dim_age_group": "SELECT age_group_key, age_band FROM dw.dim_age_group WHERE age_group_key > 0",
    "dim_admission_type": "SELECT admission_type_key, admission_type_vn, admission_group FROM dw.dim_admission_type WHERE admission_type_key > 0",
    "dim_location": "SELECT location_key, location_group FROM dw.dim_location WHERE location_role = 'DISCHARGE'",
    "dim_time": "SELECT time_key, hour_label, nursing_shift FROM dw.dim_time WHERE time_key >= 0",
}

# (cột nhiều, cột một, đang bật?) – dim_time đóng hai vai nên chỉ một quan hệ được bật, vai còn lại gọi bằng USERELATIONSHIP
QUAN_HE = [
    ("fact_episode.patient_key", "dim_patient.patient_key", True),
    ("fact_episode.admission_type_key", "dim_admission_type.admission_type_key", True),
    ("fact_episode.disch_location_key", "dim_location.location_key", True),
    ("fact_episode.age_group_key", "dim_age_group.age_group_key", True),
    ("fact_admission.patient_key", "dim_patient.patient_key", True),
    ("fact_admission.admission_type_key", "dim_admission_type.admission_type_key", True),
    ("fact_admission.disch_location_key", "dim_location.location_key", True),
    ("fact_admission.age_group_key", "dim_age_group.age_group_key", True),
    ("fact_admission.admit_time_key", "dim_time.time_key", True),
    ("fact_admission.ed_arrival_time_key", "dim_time.time_key", False),
]

SAP_XEP = {("fact_episode", "lace_group"): "lace_thu_tu"}        # Thấp, Trung bình, Cao thay vì theo bảng chữ cái

# (bảng, tên độ đo, công thức DAX, định dạng, giá trị phải ra khi chưa lọc gì)
PHAN_TRAM, SO_NGUYEN, MOT_LE = "0.0%", "#,0", "0.0"
DO_DO = [
    ("fact_episode", "Số đợt nằm viện", "CALCULATE ( COUNTROWS ( fact_episode ), fact_episode[is_inpatient] = 1 )", SO_NGUYEN, 232),
    ("fact_episode", "Tổng ngày nằm viện", "CALCULATE ( SUM ( fact_episode[los_days] ), fact_episode[is_inpatient] = 1 )", SO_NGUYEN, 1853.57),
    ("fact_episode", "Số ngày nằm trung vị", "CALCULATE ( MEDIAN ( fact_episode[los_days] ), fact_episode[is_inpatient] = 1 )", MOT_LE, 5.745),
    ("fact_episode", "Phần ngày nằm viện", "DIVIDE ( [Tổng ngày nằm viện], CALCULATE ( [Tổng ngày nằm viện], ALLSELECTED ( dim_location ) ) )", PHAN_TRAM, 1.0),
    ("fact_episode", "Tỷ lệ tử vong trong viện", "CALCULATE ( AVERAGE ( fact_episode[is_in_hospital_death] ), fact_episode[is_inpatient] = 1 )", PHAN_TRAM, 0.0647),
    ("fact_episode", "Số ca ra viện theo dõi được", "CALCULATE ( COUNTROWS ( fact_episode ), fact_episode[is_index] = 1 )", SO_NGUYEN, 212),
    ("fact_episode", "Tỷ lệ tái nhập viện 30 ngày", "CALCULATE ( AVERAGE ( fact_episode[is_readmit_30d] ), fact_episode[is_index] = 1 )", PHAN_TRAM, 0.1934),
    ("fact_episode", "Số biến cố 30 ngày", "CALCULATE ( COUNTROWS ( fact_episode ), fact_episode[is_index] = 1, fact_episode[is_readmit_30d] = 1 || fact_episode[is_death_30d] = 1 )", SO_NGUYEN, 47),
    ("fact_episode", "Tỷ lệ biến cố 30 ngày", "DIVIDE ( [Số biến cố 30 ngày], [Số ca ra viện theo dõi được] )", PHAN_TRAM, 0.2217),
    ("fact_episode", "Ngưỡng đang chọn", "SELECTEDVALUE ( 'Ngưỡng LACE'[Ngưỡng], 10 )", SO_NGUYEN, 10),
    ("fact_episode", "Số ca phải theo dõi", "VAR nguong = [Ngưỡng đang chọn] RETURN CALCULATE ( [Số ca ra viện theo dõi được], fact_episode[lace_score] >= nguong )", SO_NGUYEN, 111),
    ("fact_episode", "Phần ca phải theo dõi", "DIVIDE ( [Số ca phải theo dõi], [Số ca ra viện theo dõi được] )", PHAN_TRAM, 0.5236),
    ("fact_episode", "Phần biến cố bao được", "VAR nguong = [Ngưỡng đang chọn] RETURN DIVIDE ( CALCULATE ( [Số biến cố 30 ngày], fact_episode[lace_score] >= nguong ), [Số biến cố 30 ngày] )", PHAN_TRAM, 0.7447),
    ("fact_admission", "Lượt làm thủ tục nhập viện qua Cấp cứu", "CALCULATE ( COUNTROWS ( fact_admission ), fact_admission[is_ed_admission] = 1 )", SO_NGUYEN, 182),
    ("fact_admission", "Lượt đến Cấp cứu", "CALCULATE ( [Lượt làm thủ tục nhập viện qua Cấp cứu], USERELATIONSHIP ( fact_admission[ed_arrival_time_key], dim_time[time_key] ) )", SO_NGUYEN, 182),
    ("fact_admission", "Giờ trước nhập viện", "CALCULATE ( AVERAGE ( fact_admission[ed_wait_hours] ), fact_admission[encounter_class] = \"INPATIENT\" )", MOT_LE, 5.1695),
    ("fact_admission", "Giờ chờ giường", "CALCULATE ( AVERAGE ( fact_admission[ed_boarding_hours] ), fact_admission[encounter_class] = \"INPATIENT\" )", MOT_LE, 1.7150),
    ("fact_admission", "Phần thời gian trước nhập viện", "DIVIDE ( [Giờ trước nhập viện], [Giờ trước nhập viện] + [Giờ chờ giường] )", PHAN_TRAM, 0.7509),
    ("xet_nghiem_lap_lai", "Số lần lặp lại", "SUM ( xet_nghiem_lap_lai[so_lap_lai] )", SO_NGUYEN, 11177),
    ("xet_nghiem_lap_lai", "Phần lặp lại", "DIVIDE ( [Số lần lặp lại], SUM ( xet_nghiem_lap_lai[so_xn] ) )", PHAN_TRAM, 0.4121),
    ("xet_nghiem_lap_lai", "Lặp lại vẫn bình thường", "DIVIDE ( SUM ( xet_nghiem_lap_lai[lap_lai_van_bt] ), [Số lần lặp lại] )", PHAN_TRAM, 0.9292),
]
