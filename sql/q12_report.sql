-- Prioritize descriptive late-order burden without deploying an unpromoted model.
WITH burden AS (SELECT seller_id,COUNT(*) FILTER (WHERE is_late) AS late_orders,
COUNT(*) AS delivered_orders,AVG(review_score) AS mean_review FROM metric_orders
WHERE delivered_order GROUP BY 1 HAVING COUNT(*) >= 30)
SELECT *,SUM(late_orders) OVER (ORDER BY late_orders DESC,seller_id ROWS UNBOUNDED PRECEDING)
/NULLIF(SUM(late_orders) OVER (),0) AS cumulative_late_share FROM burden
ORDER BY late_orders DESC,seller_id LIMIT 20
