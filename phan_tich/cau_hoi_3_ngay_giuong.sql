-- Câu hỏi 3. Ngày giường dồn vào nhóm nào khi chia theo nơi bệnh nhân về sau ra viện?
-- 1 dòng = 1 nơi về. Tính trên đợt nằm viện thật; "nằm dài" = 10% đợt dài nhất.
WITH dot AS (
  SELECT discharge_destination AS noi_ve, los_days,
         NTILE(10) OVER (ORDER BY los_days DESC, episode_id) = 1 AS nam_dai
  FROM mart.dm_episode WHERE is_inpatient = 1
)
SELECT noi_ve, COUNT(*)                                                               AS so_dot,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)                              AS pct_dot,
       ROUND(SUM(los_days), 0)                                                         AS ngay_giuong,
       ROUND(100.0 * SUM(los_days) / SUM(SUM(los_days)) OVER (), 1)                    AS pct_ngay_giuong,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY los_days)::NUMERIC, 1)        AS trung_vi_ngay,
       COUNT(*) FILTER (WHERE nam_dai)                                                 AS so_dot_nam_dai
FROM dot
GROUP BY noi_ve
ORDER BY ngay_giuong DESC;
