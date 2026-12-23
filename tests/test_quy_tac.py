"""Từng quy tắc nghiệp vụ trên dữ liệu giả, đáp án tính tay (xem chú thích trong du_lieu_gia.py)."""
from decimal import Decimal as D


def dot(kho, episode_id):
    cot = "n_admissions, is_inpatient, is_index, index_exclusion, is_readmit_30d, is_readmit_30d_any, is_death_30d, los_days"
    return dict(zip(cot.split(", "), kho.hoi(f"SELECT {cot} FROM mart.dm_episode WHERE episode_id = %s", episode_id)[0]))


def test_hai_ma_noi_tiep_15_phut_la_mot_dot(kho_gia):
    d = dot(kho_gia, 101)
    assert d["n_admissions"] == 2 and d["is_inpatient"] == 1
    assert d["is_readmit_30d_any"] == 0
    assert kho_gia.mot("SELECT COUNT(*) FROM mart.dm_episode WHERE episode_id = 102") == 0


def test_moc_30_ngay(kho_gia):
    assert dot(kho_gia, 201)["is_readmit_30d"] == 1      # quay lại đúng 30 ngày
    assert dot(kho_gia, 301)["is_readmit_30d"] == 0      # quá 30 ngày một phút


def test_nhap_vien_theo_hen_khong_phai_tai_nhap_ngoai_ke_hoach(kho_gia):
    d = dot(kho_gia, 401)
    assert (d["is_readmit_30d"], d["is_readmit_30d_any"]) == (0, 1)


def test_ly_do_loai_khoi_mau_so(kho_gia):
    ly_do = {k: dot(kho_gia, k)["index_exclusion"] for k in (501, 601, 801, 1301)}
    assert ly_do == {501: "Tự ý ra viện", 601: "Tử vong trong viện", 801: "Chỉ theo dõi, không nằm viện", 1301: "Chuyển bệnh viện khác"}
    assert dot(kho_gia, 501)["is_readmit_30d"] is None   # ngoài mẫu số thì để trống, không phải 0


def test_thoi_gian_nam_vien_ca_tu_vong_tinh_toi_gio_tu_vong(kho_gia):
    assert dot(kho_gia, 601)["los_days"] == D("2.00")


def test_tu_vong_30_ngay_sau_ra_vien(kho_gia):
    assert dot(kho_gia, 701)["is_death_30d"] == 1


def test_diem_lace(kho_gia):
    assert kho_gia.hoi("SELECT lace_l, lace_a, lace_c, lace_e, lace_score, comorbidity_points FROM mart.dm_episode WHERE episode_id = 1001"
                       ) == [(4, 3, 5, 2, 14, 9)]
    assert kho_gia.mot("SELECT lace_a FROM mart.dm_episode WHERE episode_id = 402") == 0     # nhập viện theo hẹn


def test_diem_lace_o_cac_muc_chan_tren(kho_gia):
    cot = "lace_l, lace_a, lace_c, lace_e, lace_score, comorbidity_points, ed_visits_6m, prior_episodes_12m"
    assert kho_gia.hoi(f"SELECT {cot} FROM mart.dm_episode WHERE episode_id = 1703") == [(5, 0, 5, 4, 14, 4, 5, 1)]


def test_vao_theo_doi_khong_phai_tai_nhap_vien(kho_gia):
    d = dot(kho_gia, 1601)
    assert (d["is_index"], d["is_readmit_30d"], d["is_readmit_30d_any"]) == (1, 0, 0)


def test_bien_co_30_ngay_la_tai_nhap_hoac_tu_vong(kho_gia):
    ra = dict(kho_gia.hoi("SELECT episode_id, is_readmit_or_death_30d FROM mart.dm_episode WHERE episode_id IN (201, 301, 501, 701)"))
    assert ra == {201: 1, 301: 0, 501: None, 701: 1}


def test_ngay_nam_vien_thu_n(kho_gia):
    ra = kho_gia.hoi("SELECT day_n, is_last_day FROM mart.dm_inpatient_day WHERE episode_id = 201 ORDER BY 1")
    assert ra == [(0, False), (1, False), (2, True)]
    assert kho_gia.mot("SELECT COUNT(*) FROM mart.dm_inpatient_day WHERE episode_id = 801") == 0      # chỉ theo dõi


def test_boi_canh_xet_nghiem_khi_trong_hadm_id(kho_gia):
    ra = kho_gia.hoi("""SELECT f.labevent_id, f.lab_context, f.hadm_id, f.is_hadm_inferred, f.is_abnormal
                        FROM dw.fact_lab_result f ORDER BY 1""")
    assert ra == [(1, "Nội trú", 901, 1, 0),
                  (2, "Cấp cứu trước nhập viện", 901, 1, 1),
                  (3, "Cấp cứu rồi về", None, 0, 0),
                  (4, "Ngoại trú", None, 0, 1),
                  (5, "Nội trú", 901, 0, None),
                  (6, "Nội trú", 901, 0, None)]


def test_icd9_va_icd10_cung_benh_vao_mot_nhom(kho_gia):
    ra = kho_gia.hoi("SELECT icd_code, icd10_category FROM mart.dm_diagnosis WHERE hadm_id IN (1101, 1102) ORDER BY hadm_id")
    assert ra == [("4019", "I10"), ("I10", "I10")]


def test_thoi_gian_cho_cap_cuu(kho_gia):
    cot = "ed_wait_hours, ed_boarding_hours, ed_los_hours"
    assert kho_gia.hoi(f"SELECT {cot} FROM mart.dm_admission WHERE hadm_id = 1001") == [(D("3.00"), D("5.00"), D("8.00"))]
    assert kho_gia.hoi(f"SELECT {cot} FROM mart.dm_admission WHERE hadm_id = 1201") == [(None, None, D("3.00"))]    # mốc sai thứ tự


def test_thuoc(kho_gia):
    ra = {r[0]: r[1:] for r in kho_gia.hoi(
        "SELECT drug_name, is_medication, drug_class, dose_val_min, dose_val_max, duration_hours FROM mart.dm_medication")}
    assert ra["Vancomycin"] == (1, "Kháng khuẩn, kháng virus, kháng nấm", 500, 1000, 24)
    assert ra["0.9% Sodium Chloride"][0] == 0                                      # dịch pha
    assert ra["Sodium Chloride 0.9% Flush"][:2] == (0, "Dung môi, dụng cụ")        # tráng đường truyền; khoảng trắng kép đã gộp
    assert ra["Nystatin Oral Suspension"][1] != "Tim mạch"                         # "nystatin" chứa "statin"
    assert ra["Nystatin Oral Suspension"][2] == 500000
    assert ra["Aspirin"][4] is None                                                # giờ dừng trước giờ bắt đầu
    assert kho_gia.mot("SELECT n_drug_lines FROM mart.dm_admission WHERE hadm_id = 1401") == 3
    assert kho_gia.mot("SELECT COUNT(*) FROM mart.dm_hourly_event WHERE activity = 'Kê đơn thuốc'") == 3


def test_icu(kho_gia):
    ra = kho_gia.hoi("SELECT icu_stay_seq, icu_entry_group, is_icu_readmission, avg_heart_rate FROM mart.dm_icu_stay ORDER BY 1")
    assert ra == [(1, "Trong 6 giờ", 0, D("90.0")), (2, "Vào lại ICU", 1, None)]
