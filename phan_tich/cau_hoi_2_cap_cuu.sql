-- Câu hỏi 2. Giờ ở khoa Cấp cứu mất vào đoạn nào: trước hay sau khi có thủ tục nhập viện?
-- 1 dòng = 1 nhóm lượt, chỉ tính lượt nằm viện thật qua Cấp cứu và có mốc thời gian đúng thứ tự.
WITH luot AS (
  SELECT CASE WHEN ed_los_hours > 8 THEN 'Trên 8 giờ' ELSE 'Từ 8 giờ trở xuống' END AS nhom,
         ed_wait_hours AS truoc, ed_boarding_hours AS sau, ed_los_hours AS tong
  FROM mart.dm_admission
  WHERE encounter_class = 'INPATIENT' AND ed_wait_hours IS NOT NULL
)
SELECT COALESCE(nhom, 'Tất cả')                                                        AS nhom,
       COUNT(*)                                                                        AS so_luot,
       ROUND(AVG(truoc), 1)                                                            AS tb_gio_truoc,
       ROUND(AVG(sau), 1)                                                              AS tb_gio_sau,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY truoc)::NUMERIC, 1)           AS trung_vi_truoc,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY sau)::NUMERIC, 1)             AS trung_vi_sau,
       ROUND(100.0 * SUM(truoc) / SUM(tong), 1)                                        AS pct_gio_truoc,
       COUNT(*) FILTER (WHERE sau > 4)                                                 AS cho_giuong_tren_4h
FROM luot
GROUP BY ROLLUP (nhom)
ORDER BY GROUPING(nhom), nhom;
