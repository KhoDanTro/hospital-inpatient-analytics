-- Câu hỏi 4. Sau hai lần liên tiếp bình thường, xét nghiệm lặp lại trong vòng 30 giờ có cho thêm thông tin không?
-- 1 dòng = 1 bệnh nhân × 1 chỉ số × trong/ngoài ICU. Giữ bệnh nhân để tính khoảng tin cậy theo cụm.
-- "đang bù": có y lệnh bù chính chất đó trong 48 giờ trước. Tách riêng vì kết quả bình thường có thể là NHỜ thuốc bù.
-- Ngưỡng báo động: Critical Laboratory Tests and Values, University of Iowa Health Care.
WITH chi_so(label, chi_so, atc_bu, nguy_thap, nguy_cao) AS (VALUES
  ('Potassium',         'Kali',       '^(A12B|B05XA01)',          2.8, 6.2),
  ('Sodium',            'Natri',      '^(B05XA03|A12CA)',         120, 160),
  ('Magnesium',         'Magie',      '^(A12CC|B05XA05)',         1.0, 4.7),
  ('Phosphate',         'Phosphat',   '^(B05XA06|B05XA09|A12CX)', 1.0, NULL),
  ('Chloride',          'Clo',        NULL,                       NULL, NULL),
  ('Bicarbonate',       'Bicarbonat', '^B05XA02',                 NULL, NULL),
  ('Calcium, Total',    'Canxi',      '^(A12A|B05XA07)',          NULL, NULL),
  ('Creatinine',        'Creatinin',  NULL,                       NULL, NULL),
  ('Urea Nitrogen',     'Urê',        NULL,                       NULL, NULL),
  ('Hemoglobin',        'Hemoglobin', NULL,                       NULL, NULL),
  ('White Blood Cells', 'Bạch cầu',   NULL,                       NULL, NULL),
  ('Platelet Count',    'Tiểu cầu',   NULL,                       NULL, NULL)
), ket_qua AS (
  SELECT l.hadm_id, l.subject_id, c.*, l.chart_ts, l.valuenum, l.is_abnormal,
         LAG(l.is_abnormal, 1) OVER w            AS truoc_1,
         LAG(l.is_abnormal, 2) OVER w            AS truoc_2,
         l.chart_ts - LAG(l.chart_ts) OVER w     AS cach_lan_truoc
  FROM mart.dm_lab l JOIN chi_so c USING (label)
  WHERE l.lab_context = 'Nội trú' AND l.fluid = 'Blood' AND l.category <> 'Blood Gas' AND l.is_abnormal IS NOT NULL
  WINDOW w AS (PARTITION BY l.hadm_id, l.label ORDER BY l.chart_ts, l.labevent_id)
), gan_co AS (
  SELECT k.*,
         COALESCE(truoc_1 = 0 AND truoc_2 = 0 AND cach_lan_truoc <= INTERVAL '30 hours', FALSE) AS lap_lai,
         k.atc_bu IS NOT NULL AND EXISTS (
           SELECT 1 FROM mart.dm_medication m
           WHERE m.hadm_id = k.hadm_id AND m.atc_code ~ k.atc_bu
             AND m.start_ts <= k.chart_ts AND COALESCE(m.stop_ts, m.start_ts) >= k.chart_ts - INTERVAL '48 hours') AS dang_bu,
         EXISTS (SELECT 1 FROM mart.dm_icu_stay i
                 WHERE i.hadm_id = k.hadm_id AND k.chart_ts BETWEEN i.in_ts AND i.out_ts)                          AS trong_icu
  FROM ket_qua k
)
SELECT subject_id, chi_so, trong_icu,
       COUNT(*)                                                                        AS so_xn,
       COUNT(*) FILTER (WHERE lap_lai)                                                 AS so_lap_lai,
       COUNT(*) FILTER (WHERE lap_lai AND is_abnormal = 0)                             AS lap_lai_van_bt,
       COUNT(*) FILTER (WHERE lap_lai AND NOT dang_bu)                                 AS lap_lai_khong_bu,
       COUNT(*) FILTER (WHERE lap_lai AND NOT dang_bu AND is_abnormal = 0)             AS lap_lai_khong_bu_van_bt,
       COUNT(*) FILTER (WHERE lap_lai AND nguy_thap IS NOT NULL)                       AS lap_lai_co_nguong,
       COUNT(*) FILTER (WHERE lap_lai AND (valuenum <= nguy_thap OR valuenum >= nguy_cao)) AS lap_lai_bao_dong
FROM gan_co
GROUP BY subject_id, chi_so, trong_icu
ORDER BY subject_id, chi_so, trong_icu;
