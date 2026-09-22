-- Ranking exposes seller contribution and guardrails without item/payment fan-out.
WITH seller AS (SELECT seller_id,sum(delivered_gmv) delivered_gmv,
avg(is_late::INT) FILTER(WHERE delivered_order) late_rate,
avg(review_score) FILTER(WHERE review_observed) review_score,
avg((order_status='canceled')::INT) FILTER(WHERE eligible_order) cancellation_rate,
count(*) orders FROM metric_orders GROUP BY 1)
SELECT *,dense_rank() OVER(ORDER BY delivered_gmv DESC) gmv_rank FROM seller ORDER BY gmv_rank
