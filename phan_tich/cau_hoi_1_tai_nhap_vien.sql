-- Câu hỏi 1. Nếu chỉ đủ người gọi điện theo dõi một phần số ca ra viện, nên chọn ngưỡng LACE nào?
-- 1 dòng = 1 ngưỡng. Biến cố = tái nhập viện ngoài kế hoạch hoặc tử vong trong 30 ngày sau ra viện.
WITH ca AS (
  SELECT lace_score, is_readmit_or_death_30d AS bien_co FROM mart.dm_episode WHERE is_index = 1
), theo_nguong AS (
  SELECT n.nguong,
         COUNT(*)                                                            AS tong_ca,
         SUM(c.bien_co)                                                      AS tong_bien_co,
         COUNT(*) FILTER (WHERE c.lace_score >= n.nguong)                    AS ca_phai_theo_doi,
         COUNT(*) FILTER (WHERE c.lace_score >= n.nguong AND c.bien_co = 1)  AS bien_co_bat_duoc
  FROM ca c CROSS JOIN generate_series(6, 16, 2) AS n(nguong)
  GROUP BY n.nguong
)
SELECT nguong, ca_phai_theo_doi, ROUND(100.0 * ca_phai_theo_doi / tong_ca, 1)         AS pct_ca,
       bien_co_bat_duoc,         ROUND(100.0 * bien_co_bat_duoc / NULLIF(tong_bien_co, 0), 1) AS pct_bien_co,
       ROUND(100.0 * bien_co_bat_duoc / NULLIF(ca_phai_theo_doi, 0), 1)                AS pct_trung,
       ROUND(1.0 * ca_phai_theo_doi / NULLIF(bien_co_bat_duoc, 0), 1)                  AS so_ca_cho_1_bien_co
FROM theo_nguong
ORDER BY nguong;
