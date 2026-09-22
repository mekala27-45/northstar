-- NTILE uses a stable customer key to break ties and preserve reproducible quintiles.
WITH rfm AS (SELECT customer_unique_id,
date_diff('day',max(purchase_date),(SELECT max(date) FROM dim_date)) recency_days,
count(*) frequency,sum(delivered_gmv) monetary
FROM metric_orders WHERE delivered_order AND repeat_observed GROUP BY 1)
SELECT *,ntile(5) OVER(ORDER BY recency_days DESC,customer_unique_id) r_score,
ntile(5) OVER(ORDER BY frequency,customer_unique_id) f_score,
ntile(5) OVER(ORDER BY monetary,customer_unique_id) m_score
FROM rfm ORDER BY customer_unique_id
