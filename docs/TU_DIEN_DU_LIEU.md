# Từ điển dữ liệu

Tệp sinh tự động bằng `python -m etl tu-dien` từ chú thích trong `sql/02_dw_ddl.sql` và `sql/04_data_marts.sql`. Không sửa tay.

9 view cho báo cáo, 13 bảng chiều, 7 bảng sự kiện. Các view mart là chỗ nên bắt đầu đọc.

## `mart.dm_admission`

1 dòng = 1 lượt nhập viện (hadm_id), gồm cả lượt chỉ theo dõi. Lọc encounter_class = 'INPATIENT' khi nói về nằm viện.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `hadm_id` | BIGINT | Mã lượt nhập viện (khoá suy biến) |
| `episode_id` | BIGINT | Mã đợt điều trị (nối sang fact_episode) |
| `subject_id` | BIGINT | Mã bệnh nhân của MIMIC (đã khử định danh) |
| `gender_label` | VARCHAR | Giới tính: Nam · Nữ |
| `anchor_year_group` | VARCHAR | Giai đoạn năm thật: 2011 - 2013 · 2014 - 2016 |
| `age_band` | VARCHAR | Nhóm tuổi: 18–39 · 40–59 · 60–74 · 75–89 · ≥90 |
| `age_at_admit` | SMALLINT | Tuổi lúc nhập viện |
| `encounter_class` | VARCHAR | INPATIENT · OBSERVATION |
| `admission_type_vn` | VARCHAR | Loại nhập viện (tên tiếng Việt) |
| `admission_group` | VARCHAR | Nhóm: Cấp cứu · Khẩn · Theo kế hoạch · Theo dõi rồi nhập viện · Chỉ theo dõi |
| `is_planned` | BOOLEAN | TRUE nếu nhập viện theo hẹn |
| `admit_source` | VARCHAR | Nhóm nơi đến |
| `discharge_destination` | VARCHAR | Nhóm nơi bệnh nhân về sau ra viện |
| `insurance` | VARCHAR | Medicare · Medicaid · Other |
| `first_service` | VARCHAR | Khoa điều trị đầu tiên |
| `service_group` | VARCHAR | Nhóm khoa: Nội khoa · Ngoại khoa · Sản phụ khoa… |
| `ed_arrival_hour` | SMALLINT | Giờ đến khoa Cấp cứu (0–23), NULL nếu không qua Cấp cứu |
| `admit_hour` | SMALLINT | Giờ làm thủ tục nhập viện (0–23), không phải giờ bệnh nhân đến |
| `admit_shift` | VARCHAR | Ca trực lúc làm thủ tục nhập viện |
| `ed_wait_hours` | NUMERIC | Giờ từ lúc đến cấp cứu tới lúc nhập viện (NULL nếu mốc sai thứ tự) |
| `ed_boarding_hours` | NUMERIC | Giờ nằm chờ ở cấp cứu sau khi đã nhập viện (NULL nếu mốc sai thứ tự) |
| `ed_los_hours` | NUMERIC | Tổng giờ ở khoa cấp cứu |
| `is_ed_admission` | SMALLINT | 1 = có qua khoa cấp cứu |
| `los_days` | NUMERIC | Số ngày nằm viện |
| `is_icu_admission` | SMALLINT | 1 = có nằm ICU |
| `icu_days` | NUMERIC | Tổng ngày ICU |
| `is_in_hospital_death` | SMALLINT | 1 = tử vong trong viện |
| `apr_severity` | SMALLINT | Mức độ nặng APR-DRG 1–4, chỉ biết SAU khi ra viện |
| `primary_diagnosis_group` | TEXT | Nhóm bệnh của chẩn đoán chính (đã gộp ICD-9 và ICD-10) |
| `primary_chapter` | VARCHAR | Chương bệnh của chẩn đoán chính |
| `n_diagnoses` | SMALLINT | Số chẩn đoán |
| `n_drug_lines` | INT | Số dòng thuốc thật (không tính dung môi, dịch pha, dụng cụ) |
| `n_lab_tests` | INT | Số kết quả xét nghiệm từ lúc tiếp xúc tới lúc ra viện |

## `mart.dm_bed_usage`

1 dòng = 1 lần nằm tại 1 đơn vị. Dùng để tính ngày giường.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `transfer_id` | BIGINT | Mã lần chuyển |
| `hadm_id` | BIGINT | Mã lượt (NULL = khám cấp cứu rồi về) |
| `eventtype` | VARCHAR | ed · admit · transfer |
| `careunit_name` | VARCHAR | Tên đơn vị trong MIMIC |
| `unit_type` | VARCHAR | Loại đơn vị: ICU · Step-down · Khoa nội · Khoa ngoại · Cấp cứu… |
| `care_level` | VARCHAR | Mức chăm sóc (6 mức) |
| `is_icu` | BOOLEAN | TRUE nếu là đơn vị hồi sức tích cực |
| `in_ts` | TIMESTAMP | Thời điểm vào đơn vị |
| `out_ts` | TIMESTAMP | Thời điểm rời đơn vị |
| `in_hour` | SMALLINT | Giờ vào đơn vị (0–23) |
| `in_shift` | VARCHAR | Ca trực lúc vào đơn vị |
| `duration_hours` | NUMERIC | Số giờ-giường |
| `bed_days` | NUMERIC | Số ngày giường = số giờ nằm / 24 |

## `mart.dm_diagnosis`

1 dòng = 1 mã chẩn đoán của 1 lượt. Đếm bệnh theo category_name (đã gộp ICD-9 và ICD-10) bằng COUNT(DISTINCT hadm_id), không đếm theo icd_code.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `hadm_id` | BIGINT | Mã lượt nhập viện (khoá suy biến) |
| `seq_num` | SMALLINT | Thứ tự ưu tiên của chẩn đoán |
| `is_primary` | SMALLINT | 1 = chẩn đoán chính |
| `icd_code` | VARCHAR | Mã ICD gốc |
| `icd_version` | SMALLINT | Phiên bản 9 · 10 |
| `long_title` | TEXT | Tên chẩn đoán (tiếng Anh) |
| `icd10_category` | VARCHAR | Nhóm ICD-10 (3 ký tự) dùng chung cho cả hai phiên bản |
| `category_name` | TEXT | Tên nhóm bệnh |
| `chapter_name` | VARCHAR | Chương bệnh đã hài hoà ICD-9 và ICD-10 |
| `is_status_code` | BOOLEAN | TRUE nếu là mã tình trạng/tiền sử/nguyên nhân ngoài (Z, V–Y), không phải bệnh |
| `encounter_class` | VARCHAR | INPATIENT · OBSERVATION |
| `is_in_hospital_death` | SMALLINT | 1 = tử vong trong viện |
| `los_days` | NUMERIC | Số ngày nằm viện |

## `mart.dm_episode`

1 dòng = 1 đợt điều trị (các lượt nối tiếp trong vòng 1 giờ đã gộp). Lọc is_index = 1 khi tính tái nhập viện và LACE, lọc is_inpatient = 1 khi tính số ngày nằm.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `episode_id` | BIGINT | Mã đợt = hadm_id đầu tiên |
| `subject_id` | BIGINT | Mã bệnh nhân của MIMIC (đã khử định danh) |
| `gender_label` | VARCHAR | Giới tính: Nam · Nữ |
| `anchor_year_group` | VARCHAR | Giai đoạn năm thật: 2011 - 2013 · 2014 - 2016 |
| `age_band` | VARCHAR | Nhóm tuổi: 18–39 · 40–59 · 60–74 · 75–89 · ≥90 |
| `admission_group` | VARCHAR | Nhóm: Cấp cứu · Khẩn · Theo kế hoạch · Theo dõi rồi nhập viện · Chỉ theo dõi |
| `discharge_destination` | VARCHAR | Nhóm nơi bệnh nhân về khi kết thúc đợt |
| `n_admissions` | SMALLINT | Số hadm_id được gộp |
| `is_inpatient` | SMALLINT | 1 = có ít nhất một lượt nằm viện thật |
| `is_planned` | SMALLINT | 1 = đợt bắt đầu theo hẹn |
| `los_days` | NUMERIC | Số ngày của đợt |
| `is_in_hospital_death` | SMALLINT | 1 = tử vong trong viện |
| `is_index` | SMALLINT | 1 = được tính vào mẫu số tái nhập viện |
| `index_exclusion` | VARCHAR | Lý do bị loại khỏi mẫu số |
| `days_to_next` | NUMERIC | Số ngày tới đợt nội trú kế tiếp |
| `is_readmit_30d` | SMALLINT | 1 = tái nhập nội trú NGOÀI KẾ HOẠCH trong 30 ngày (NULL nếu không thuộc mẫu số) |
| `is_readmit_30d_any` | SMALLINT | 1 = tái nhập nội trú vì mọi lý do trong 30 ngày |
| `is_death_30d` | SMALLINT | 1 = tử vong trong 30 ngày sau ra viện |
| `is_readmit_or_death_30d` | SMALLINT | 1 = tái nhập viện ngoài kế hoạch hoặc tử vong trong 30 ngày sau ra viện (NULL nếu không thuộc mẫu số) |
| `prior_episodes_12m` | SMALLINT | Số đợt nội trú trong 12 tháng trước |
| `ed_visits_6m` | SMALLINT | Số lần vào cấp cứu trong 6 tháng trước (không tính lần này) |
| `comorbidity_points` | SMALLINT | Điểm bệnh kèm theo trọng số của LACE |
| `lace_l` | SMALLINT | LACE – L: điểm số ngày nằm viện (0–7) |
| `lace_a` | SMALLINT | LACE – A: 3 nếu nhập viện cấp cứu/không hẹn |
| `lace_c` | SMALLINT | LACE – C: điểm bệnh kèm (0–5) |
| `lace_e` | SMALLINT | LACE – E: điểm số lần vào cấp cứu (0–4) |
| `lace_score` | SMALLINT | Tổng điểm LACE (0–19) |
| `lace_group` | VARCHAR | Thấp (0–4) · Trung bình (5–9) · Cao (≥10) |
| `lace_expected_risk` | NUMERIC | Xác suất biến cố dự kiến theo điểm LACE trong bài gốc (0–1) |

## `mart.dm_hourly_event`

1 dòng = 1 sự kiện trong ngày, để so nhịp 24 giờ giữa các khâu.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `activity` | TEXT | Loại sự kiện |
| `hadm_id` | BIGINT | Mã lượt nhập viện (khoá suy biến) |
| `hour_of_day` | SMALLINT | Giờ xảy ra (0–23) |
| `hour_label` | VARCHAR | Nhãn khung giờ, ví dụ '07:00–07:59' |
| `day_part` | VARCHAR | Buổi: Đêm (0–5h) · Sáng (6–11h) · Chiều (12–17h) · Tối (18–23h) |
| `nursing_shift` | VARCHAR | Ca trực: Ca 1 (07–15) · Ca 2 (15–23) · Ca 3 (23–07) |

## `mart.dm_icu_stay`

1 dòng = 1 đợt nằm ICU (stay_id). Một lượt nhập viện có thể vào ICU nhiều lần.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `stay_id` | BIGINT | Mã đợt ICU |
| `hadm_id` | BIGINT | Mã lượt nhập viện (khoá suy biến) |
| `first_careunit` | VARCHAR | Đơn vị ICU đầu tiên của đợt |
| `is_true_icu` | BOOLEAN | FALSE nếu đơn vị thật ra là chăm sóc trung gian (step-down) |
| `in_ts` | TIMESTAMP | Thời điểm vào ICU |
| `out_ts` | TIMESTAMP | Thời điểm rời ICU |
| `icu_in_hour` | SMALLINT | Giờ vào ICU (0–23) |
| `icu_in_shift` | VARCHAR | Ca trực lúc vào ICU |
| `icu_stay_seq` | SMALLINT | Đợt ICU thứ mấy trong lượt |
| `icu_entry_group` | VARCHAR | Trong 6 giờ · 6–24 giờ · Sau 24 giờ · Vào lại ICU |
| `hours_admit_to_icu` | NUMERIC | Giờ từ nhập viện tới vào ICU |
| `icu_los_days` | NUMERIC | Số ngày nằm ICU |
| `is_icu_readmission` | SMALLINT | 1 = vào lại ICU trong cùng lượt |
| `is_death_in_icu` | SMALLINT | 1 = tử vong khi đang nằm ICU |
| `is_in_hospital_death` | SMALLINT | 1 = tử vong trong viện |
| `avg_heart_rate` | NUMERIC | Nhịp tim trung bình |
| `avg_resp_rate` | NUMERIC | Nhịp thở trung bình |
| `avg_spo2` | NUMERIC | SpO2 trung bình |
| `avg_map` | NUMERIC | Huyết áp trung bình |
| `dq_outside_admission` | SMALLINT | 1 = giờ ICU lệch khỏi khoảng nhập–ra viện |

## `mart.dm_inpatient_day`

1 dòng = 1 đợt nằm viện × 1 ngày thứ N. Đếm dòng theo day_n để biết bao nhiêu đợt còn nằm viện.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `episode_id` | BIGINT | Mã đợt = hadm_id đầu tiên |
| `day_n` | INT | Ngày thứ N của đợt, ngày 0 là ngày nhập viện (theo ngày lịch) |
| `is_last_day` | BOOLEAN | TRUE = ngày ra viện hoặc tử vong |
| `is_in_hospital_death` | SMALLINT | 1 = tử vong trong viện |

## `mart.dm_lab`

1 dòng = 1 kết quả xét nghiệm. Lọc lab_context = 'Nội trú' khi nói về xét nghiệm trong lúc nằm viện.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `labevent_id` | BIGINT | Mã kết quả |
| `hadm_id` | BIGINT | Mã lượt, gồm cả lượt suy ra theo thời gian |
| `subject_id` | BIGINT | Mã bệnh nhân của MIMIC (đã khử định danh) |
| `specimen_id` | BIGINT | Mã mẫu bệnh phẩm |
| `lab_context` | VARCHAR | Nội trú · Cấp cứu trước nhập viện · Cấp cứu rồi về · Ngoại trú |
| `label` | VARCHAR | Tên xét nghiệm (tiếng Anh) |
| `fluid` | VARCHAR | Loại bệnh phẩm |
| `category` | VARCHAR | Hematology · Chemistry · Blood Gas |
| `priority` | VARCHAR | STAT (khẩn) · ROUTINE · UNKNOWN |
| `chart_ts` | TIMESTAMP | Thời điểm lấy mẫu |
| `chart_hour` | SMALLINT | Giờ lấy mẫu (0–23) |
| `nursing_shift` | VARCHAR | Ca trực: Ca 1 (07–15) · Ca 2 (15–23) · Ca 3 (23–07) |
| `valuenum` | NUMERIC | Giá trị số |
| `valueuom` | VARCHAR | Đơn vị |
| `ref_range_lower` | NUMERIC | Cận dưới khoảng tham chiếu |
| `ref_range_upper` | NUMERIC | Cận trên khoảng tham chiếu |
| `is_abnormal` | SMALLINT | 1/0; NULL nếu không đủ dữ kiện để kết luận |

## `mart.dm_medication`

1 dòng = 1 thành phần trong y lệnh thuốc. Lọc is_medication = 1 để bỏ dung môi, dịch pha, dụng cụ.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `rx_row_id` | BIGINT | Mã dòng thuốc |
| `hadm_id` | BIGINT | Mã lượt nhập viện |
| `pharmacy_id` | BIGINT | Mã y lệnh dược (lặp khi có nhiều thành phần) |
| `drug_name` | VARCHAR | Cách viết phổ biến nhất trong nguồn |
| `ingredient` | VARCHAR | Hoạt chất |
| `atc_code` | VARCHAR | Mã ATC của WHO |
| `drug_class` | VARCHAR | Nhóm thuốc theo ATC bậc 1 (dịch truyền tách riêng) |
| `is_medication` | SMALLINT | 1 = thuốc thật (MAIN/ADDITIVE và không phải dung môi) |
| `drug_type` | VARCHAR | MAIN (thuốc chính) · BASE (dịch pha) · ADDITIVE |
| `route_code` | VARCHAR | Mã đường dùng gốc |
| `route_group` | VARCHAR | Nhóm đường dùng |
| `dose_val_min` | NUMERIC | Liều tối thiểu |
| `dose_val_max` | NUMERIC | Liều tối đa |
| `dose_unit` | VARCHAR | Đơn vị liều |
| `duration_hours` | NUMERIC | Thời lượng (NULL nếu thiếu hoặc sai mốc) |
| `start_ts` | TIMESTAMP | Thời điểm bắt đầu |
| `stop_ts` | TIMESTAMP | Thời điểm dừng (NULL nếu thiếu hoặc sớm hơn lúc bắt đầu) |
| `start_hour` | SMALLINT | Giờ bắt đầu dùng thuốc (0–23) |
| `start_shift` | VARCHAR | Ca trực lúc bắt đầu dùng thuốc |

## `dw.dim_admission_type`



| Cột | Kiểu | Mô tả |
|---|---|---|
| `admission_type_key` | INT | Khoá loại nhập viện |
| `admission_type` | VARCHAR | Tên gốc trong MIMIC |
| `admission_type_vn` | VARCHAR | Loại nhập viện (tên tiếng Việt) |
| `admission_group` | VARCHAR | Nhóm: Cấp cứu · Khẩn · Theo kế hoạch · Theo dõi rồi nhập viện · Chỉ theo dõi |
| `encounter_class` | VARCHAR | INPATIENT (nằm viện) · OBSERVATION (chỉ theo dõi) |
| `is_planned` | BOOLEAN | TRUE nếu nhập viện theo hẹn |

## `dw.dim_age_group`



| Cột | Kiểu | Mô tả |
|---|---|---|
| `age_group_key` | SMALLINT | Khoá nhóm tuổi |
| `age_band` | VARCHAR | Nhóm tuổi: 18–39 · 40–59 · 60–74 · 75–89 · ≥90 |
| `age_from` | SMALLINT | Cận dưới (tuổi) |
| `age_to` | SMALLINT | Cận trên (tuổi) |

## `dw.dim_careunit`



| Cột | Kiểu | Mô tả |
|---|---|---|
| `careunit_key` | INT | Khoá đơn vị điều trị |
| `careunit_name` | VARCHAR | Tên đơn vị trong MIMIC |
| `unit_type` | VARCHAR | Loại đơn vị: ICU · Step-down · Khoa nội · Khoa ngoại · Cấp cứu… |
| `care_level` | VARCHAR | Mức chăm sóc (6 mức) |
| `is_icu` | BOOLEAN | TRUE nếu là đơn vị hồi sức tích cực |

## `dw.dim_date`

Lịch ngày. MIMIC dời ngày riêng cho từng bệnh nhân: KHÔNG phân tích theo tháng, quý, năm, thứ.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `date_key` | INT | Khoá ngày dạng yyyymmdd |
| `full_date` | DATE | Ngày (đã dời), chỉ dùng để tính khoảng cách |
| `year_month` | CHAR | 'YYYY-MM' (đã dời), chỉ dùng kỹ thuật |

## `dw.dim_diagnosis`

Chỉ nạp mã có phát sinh (bản bài tập nạp cả từ điển 109.775 mã trong khi chỉ dùng 1.474).

| Cột | Kiểu | Mô tả |
|---|---|---|
| `diagnosis_key` | INT | Khoá chẩn đoán |
| `icd_code` | VARCHAR | Mã ICD gốc |
| `icd_version` | SMALLINT | Phiên bản 9 · 10 |
| `long_title` | TEXT | Tên chẩn đoán (tiếng Anh) |
| `icd10_code` | VARCHAR | Mã ICD-10 quy đổi (GEM của CMS); NULL nếu không quy đổi được |
| `icd10_category` | VARCHAR | Nhóm ICD-10 (3 ký tự) dùng chung cho cả hai phiên bản |
| `category_name` | TEXT | Tên nhóm bệnh |
| `chapter_name` | VARCHAR | Chương bệnh đã hài hoà ICD-9 và ICD-10 |
| `is_status_code` | BOOLEAN | TRUE nếu là mã tình trạng/tiền sử/nguyên nhân ngoài (Z, V–Y), không phải bệnh |

## `dw.dim_drug`



| Cột | Kiểu | Mô tả |
|---|---|---|
| `drug_key` | INT | Khoá thuốc |
| `drug_std` | VARCHAR | Tên đã chuẩn hoá (chữ thường, gộp khoảng trắng) |
| `drug_name` | VARCHAR | Cách viết phổ biến nhất trong nguồn |
| `ingredient` | VARCHAR | Hoạt chất |
| `atc_code` | VARCHAR | Mã ATC của WHO |
| `drug_class` | VARCHAR | Nhóm thuốc theo ATC bậc 1 (dịch truyền tách riêng) |
| `is_diluent` | BOOLEAN | TRUE nếu là dung môi, dụng cụ, tráng đường truyền |

## `dw.dim_insurance`



| Cột | Kiểu | Mô tả |
|---|---|---|
| `insurance_key` | INT | Khoá bảo hiểm |
| `insurance` | VARCHAR | Medicare · Medicaid · Other |
| `payer_type` | VARCHAR | Nhóm chi trả: Công · Khác |

## `dw.dim_lab_item`



| Cột | Kiểu | Mô tả |
|---|---|---|
| `lab_item_key` | INT | Khoá mục xét nghiệm |
| `itemid` | INT | Mã xét nghiệm của MIMIC |
| `label` | VARCHAR | Tên xét nghiệm (tiếng Anh) |
| `fluid` | VARCHAR | Loại bệnh phẩm |
| `category` | VARCHAR | Hematology · Chemistry · Blood Gas |

## `dw.dim_location`

Nơi đến và nơi ra viện dùng chung một bảng (role-playing), phân biệt bằng location_role.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `location_key` | INT | Khoá địa điểm |
| `location_role` | VARCHAR | ADMISSION (nơi đến) · DISCHARGE (nơi ra viện) |
| `location_name` | VARCHAR | Tên gốc trong MIMIC |
| `location_group` | VARCHAR | Nhóm địa điểm bằng tiếng Việt |

## `dw.dim_patient`

Bệnh nhân (SCD loại 1: giữ giá trị của lần nhập viện gần nhất).

| Cột | Kiểu | Mô tả |
|---|---|---|
| `patient_key` | INT | Khoá bệnh nhân |
| `subject_id` | BIGINT | Mã bệnh nhân của MIMIC (đã khử định danh) |
| `gender_label` | VARCHAR | Giới tính: Nam · Nữ |
| `anchor_age` | SMALLINT | Tuổi ở năm mốc |
| `is_age_capped` | BOOLEAN | TRUE nếu tuổi thật > 89 (MIMIC gộp về 91) |
| `anchor_year_group` | VARCHAR | Giai đoạn năm thật: 2011 - 2013 · 2014 - 2016 |
| `race_group` | VARCHAR | Nhóm chủng tộc (lần gần nhất có ghi nhận) |
| `marital_status` | VARCHAR | Tình trạng hôn nhân (lần gần nhất) |
| `dod` | DATE | Ngày tử vong (đã dời); NULL = không ghi nhận |

## `dw.dim_route`



| Cột | Kiểu | Mô tả |
|---|---|---|
| `route_key` | INT | Khoá đường dùng |
| `route_code` | VARCHAR | Mã đường dùng gốc |
| `route_group` | VARCHAR | Nhóm đường dùng |

## `dw.dim_service`



| Cột | Kiểu | Mô tả |
|---|---|---|
| `service_key` | INT | Khoá khoa điều trị |
| `service_code` | VARCHAR | Mã khoa của MIMIC |
| `service_name` | VARCHAR | Tên khoa |
| `service_group` | VARCHAR | Nhóm khoa: Nội khoa · Ngoại khoa · Sản phụ khoa… |

## `dw.dim_time`

Giờ trong ngày. Giờ được bảo toàn khi dời ngày nên phân tích được.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `time_key` | SMALLINT | Giờ 0–23; -1 = không có mốc giờ |
| `hour_label` | VARCHAR | Nhãn khung giờ, ví dụ '07:00–07:59' |
| `day_part` | VARCHAR | Buổi: Đêm (0–5h) · Sáng (6–11h) · Chiều (12–17h) · Tối (18–23h) |
| `nursing_shift` | VARCHAR | Ca trực: Ca 1 (07–15) · Ca 2 (15–23) · Ca 3 (23–07) |

## `dw.fact_admission`

1) Lượt nhập viện – 1 dòng / hadm_id (gồm cả lượt chỉ theo dõi, phân biệt bằng encounter_class)

| Cột | Kiểu | Mô tả |
|---|---|---|
| `hadm_id` | BIGINT | Mã lượt nhập viện (khoá suy biến) |
| `episode_id` | BIGINT | Mã đợt điều trị (nối sang fact_episode) |
| `patient_key` | INT | Bệnh nhân |
| `admit_date_key` | INT | Ngày nhập viện |
| `disch_date_key` | INT | Ngày ra viện |
| `admit_time_key` | SMALLINT | Giờ làm thủ tục nhập viện |
| `ed_arrival_time_key` | SMALLINT | Giờ đến khoa cấp cứu (-1 nếu không qua cấp cứu) |
| `admission_type_key` | INT | Loại nhập viện |
| `admit_location_key` | INT | Nơi đến |
| `disch_location_key` | INT | Nơi ra viện |
| `insurance_key` | INT | Bảo hiểm tại lượt này |
| `age_group_key` | SMALLINT | Nhóm tuổi lúc nhập viện |
| `primary_diagnosis_key` | INT | Chẩn đoán chính (seq_num = 1) |
| `first_service_key` | INT | Khoa điều trị đầu tiên |
| `encounter_class` | VARCHAR | INPATIENT · OBSERVATION |
| `admit_ts` | TIMESTAMP | Thời điểm nhập viện |
| `disch_ts` | TIMESTAMP | Thời điểm ra viện hoặc tử vong |
| `ed_arrival_ts` | TIMESTAMP | Thời điểm đến khoa cấp cứu |
| `admission_seq` | SMALLINT | Lượt thứ mấy của bệnh nhân |
| `age_at_admit` | SMALLINT | Tuổi lúc nhập viện |
| `los_days` | NUMERIC | Số ngày nằm viện |
| `ed_wait_hours` | NUMERIC | Giờ từ lúc đến cấp cứu tới lúc nhập viện (NULL nếu mốc sai thứ tự) |
| `ed_boarding_hours` | NUMERIC | Giờ nằm chờ ở cấp cứu sau khi đã nhập viện (NULL nếu mốc sai thứ tự) |
| `ed_los_hours` | NUMERIC | Tổng giờ ở khoa cấp cứu |
| `apr_severity` | SMALLINT | Mức độ nặng APR-DRG 1–4, chỉ biết SAU khi ra viện |
| `apr_mortality_risk` | SMALLINT | Nguy cơ tử vong APR-DRG 1–4, chỉ biết SAU khi ra viện |
| `n_diagnoses` | SMALLINT | Số chẩn đoán |
| `n_icu_stays` | SMALLINT | Số đợt ICU |
| `icu_days` | NUMERIC | Tổng ngày ICU |
| `n_drug_lines` | INT | Số dòng thuốc thật (không tính dung môi, dịch pha, dụng cụ) |
| `n_lab_tests` | INT | Số kết quả xét nghiệm từ lúc tiếp xúc tới lúc ra viện |
| `is_ed_admission` | SMALLINT | 1 = có qua khoa cấp cứu |
| `is_icu_admission` | SMALLINT | 1 = có nằm ICU |
| `is_in_hospital_death` | SMALLINT | 1 = tử vong trong viện |

## `dw.fact_diagnosis`

3) Chẩn đoán – 1 dòng / mã ICD trong 1 lượt

| Cột | Kiểu | Mô tả |
|---|---|---|
| `hadm_id` | BIGINT | Mã lượt nhập viện |
| `seq_num` | SMALLINT | Thứ tự ưu tiên của chẩn đoán |
| `patient_key` | INT | Bệnh nhân |
| `diagnosis_key` | INT | Chẩn đoán |
| `is_primary` | SMALLINT | 1 = chẩn đoán chính |

## `dw.fact_episode`

2) Đợt điều trị – 1 dòng / đợt (các hadm_id nối tiếp ≤ 1 giờ được gộp). Nền cho chỉ số tái nhập viện và LACE.

| Cột | Kiểu | Mô tả |
|---|---|---|
| `episode_id` | BIGINT | Mã đợt = hadm_id đầu tiên |
| `patient_key` | INT | Bệnh nhân |
| `admit_date_key` | INT | Ngày bắt đầu đợt |
| `disch_date_key` | INT | Ngày kết thúc đợt |
| `admission_type_key` | INT | Loại nhập viện của lượt đầu |
| `disch_location_key` | INT | Nơi ra viện của lượt cuối |
| `age_group_key` | SMALLINT | Nhóm tuổi lúc bắt đầu đợt |
| `n_admissions` | SMALLINT | Số hadm_id được gộp |
| `admit_ts` | TIMESTAMP | Bắt đầu đợt |
| `disch_ts` | TIMESTAMP | Kết thúc đợt |
| `is_inpatient` | SMALLINT | 1 = có ít nhất một lượt nằm viện thật |
| `is_planned` | SMALLINT | 1 = đợt bắt đầu theo hẹn |
| `los_days` | NUMERIC | Số ngày của đợt |
| `is_in_hospital_death` | SMALLINT | 1 = tử vong trong viện |
| `is_index` | SMALLINT | 1 = được tính vào mẫu số tái nhập viện |
| `index_exclusion` | VARCHAR | Lý do bị loại khỏi mẫu số |
| `days_to_next` | NUMERIC | Số ngày tới đợt nội trú kế tiếp |
| `is_readmit_30d` | SMALLINT | 1 = tái nhập nội trú NGOÀI KẾ HOẠCH trong 30 ngày (NULL nếu không thuộc mẫu số) |
| `is_readmit_30d_any` | SMALLINT | 1 = tái nhập nội trú vì mọi lý do trong 30 ngày |
| `is_death_30d` | SMALLINT | 1 = tử vong trong 30 ngày sau ra viện |
| `prior_episodes_12m` | SMALLINT | Số đợt nội trú trong 12 tháng trước |
| `ed_visits_6m` | SMALLINT | Số lần vào cấp cứu trong 6 tháng trước (không tính lần này) |
| `comorbidity_points` | SMALLINT | Điểm bệnh kèm theo trọng số của LACE |
| `lace_l` | SMALLINT | LACE – L: điểm số ngày nằm viện (0–7) |
| `lace_a` | SMALLINT | LACE – A: 3 nếu nhập viện cấp cứu/không hẹn |
| `lace_c` | SMALLINT | LACE – C: điểm bệnh kèm (0–5) |
| `lace_e` | SMALLINT | LACE – E: điểm số lần vào cấp cứu (0–4) |
| `lace_score` | SMALLINT | Tổng điểm LACE (0–19) |
| `lace_group` | VARCHAR | Thấp (0–4) · Trung bình (5–9) · Cao (≥10) |

## `dw.fact_icu_stay`

5) Đợt ICU – 1 dòng / stay_id

| Cột | Kiểu | Mô tả |
|---|---|---|
| `stay_id` | BIGINT | Mã đợt ICU |
| `hadm_id` | BIGINT | Mã lượt nhập viện |
| `patient_key` | INT | Bệnh nhân |
| `first_careunit_key` | INT | Đơn vị ICU đầu tiên |
| `last_careunit_key` | INT | Đơn vị ICU cuối cùng |
| `in_date_key` | INT | Ngày vào ICU |
| `in_time_key` | SMALLINT | Giờ vào ICU |
| `in_ts` | TIMESTAMP | Thời điểm vào ICU |
| `out_ts` | TIMESTAMP | Thời điểm rời ICU |
| `icu_stay_seq` | SMALLINT | Đợt ICU thứ mấy trong lượt |
| `icu_los_days` | NUMERIC | Số ngày nằm ICU |
| `hours_admit_to_icu` | NUMERIC | Giờ từ nhập viện tới vào ICU |
| `icu_entry_group` | VARCHAR | Trong 6 giờ · 6–24 giờ · Sau 24 giờ · Vào lại ICU |
| `is_icu_readmission` | SMALLINT | 1 = vào lại ICU trong cùng lượt |
| `is_death_in_icu` | SMALLINT | 1 = tử vong khi đang nằm ICU |
| `avg_heart_rate` | NUMERIC | Nhịp tim trung bình |
| `avg_resp_rate` | NUMERIC | Nhịp thở trung bình |
| `avg_spo2` | NUMERIC | SpO2 trung bình |
| `avg_map` | NUMERIC | Huyết áp trung bình |
| `dq_outside_admission` | SMALLINT | 1 = giờ ICU lệch khỏi khoảng nhập–ra viện |

## `dw.fact_lab_result`

7) Kết quả xét nghiệm – 1 dòng / labevent_id

| Cột | Kiểu | Mô tả |
|---|---|---|
| `labevent_id` | BIGINT | Mã kết quả |
| `hadm_id` | BIGINT | Mã lượt, gồm cả lượt suy ra theo thời gian |
| `specimen_id` | BIGINT | Mã mẫu bệnh phẩm |
| `patient_key` | INT | Bệnh nhân |
| `lab_item_key` | INT | Mục xét nghiệm |
| `chart_date_key` | INT | Ngày lấy mẫu |
| `chart_time_key` | SMALLINT | Giờ lấy mẫu |
| `chart_ts` | TIMESTAMP | Thời điểm lấy mẫu |
| `lab_context` | VARCHAR | Nội trú · Cấp cứu trước nhập viện · Cấp cứu rồi về · Ngoại trú |
| `is_hadm_inferred` | SMALLINT | 1 = nguồn để trống hadm_id, kho suy ra theo thời gian |
| `priority` | VARCHAR | STAT (khẩn) · ROUTINE · UNKNOWN |
| `valuenum` | NUMERIC | Giá trị số |
| `valueuom` | VARCHAR | Đơn vị |
| `ref_range_lower` | NUMERIC | Cận dưới khoảng tham chiếu |
| `ref_range_upper` | NUMERIC | Cận trên khoảng tham chiếu |
| `is_abnormal` | SMALLINT | 1/0; NULL nếu không đủ dữ kiện để kết luận |

## `dw.fact_prescription`

6) Kê đơn – 1 dòng / thành phần trong 1 y lệnh

| Cột | Kiểu | Mô tả |
|---|---|---|
| `rx_row_id` | BIGINT | Mã dòng thuốc |
| `hadm_id` | BIGINT | Mã lượt nhập viện |
| `pharmacy_id` | BIGINT | Mã y lệnh dược (lặp khi có nhiều thành phần) |
| `patient_key` | INT | Bệnh nhân |
| `drug_key` | INT | Thuốc |
| `route_key` | INT | Đường dùng |
| `start_date_key` | INT | Ngày bắt đầu |
| `start_time_key` | SMALLINT | Giờ bắt đầu |
| `start_ts` | TIMESTAMP | Thời điểm bắt đầu |
| `stop_ts` | TIMESTAMP | Thời điểm dừng (NULL nếu thiếu hoặc sớm hơn lúc bắt đầu) |
| `drug_type` | VARCHAR | MAIN (thuốc chính) · BASE (dịch pha) · ADDITIVE |
| `is_medication` | SMALLINT | 1 = thuốc thật (MAIN/ADDITIVE và không phải dung môi) |
| `dose_val_min` | NUMERIC | Liều tối thiểu |
| `dose_val_max` | NUMERIC | Liều tối đa |
| `dose_unit` | VARCHAR | Đơn vị liều |
| `duration_hours` | NUMERIC | Thời lượng (NULL nếu thiếu hoặc sai mốc) |
| `dq_stop_before_start` | SMALLINT | 1 = giờ dừng sớm hơn giờ bắt đầu |

## `dw.fact_transfer`

4) Nằm tại đơn vị – 1 dòng / lần nằm tại 1 khoa

| Cột | Kiểu | Mô tả |
|---|---|---|
| `transfer_id` | BIGINT | Mã lần chuyển |
| `hadm_id` | BIGINT | Mã lượt (NULL = khám cấp cứu rồi về) |
| `patient_key` | INT | Bệnh nhân |
| `careunit_key` | INT | Đơn vị |
| `in_date_key` | INT | Ngày vào đơn vị |
| `in_time_key` | SMALLINT | Giờ vào đơn vị |
| `in_ts` | TIMESTAMP | Thời điểm vào đơn vị |
| `out_ts` | TIMESTAMP | Thời điểm rời đơn vị |
| `eventtype` | VARCHAR | ed · admit · transfer |
| `duration_hours` | NUMERIC | Số giờ-giường |
