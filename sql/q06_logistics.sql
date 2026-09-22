-- Aggregate only observable delivered outcomes; geography is an order-grain grouping.
SELECT customer_state,count(*) orders,avg(is_late::INT) late_rate,
avg(delivery_days) mean_delivery_days,avg(date_diff('day',estimated_date,delivered_date)) mean_delay_days
FROM metric_orders WHERE delivered_order GROUP BY 1 ORDER BY late_rate DESC
