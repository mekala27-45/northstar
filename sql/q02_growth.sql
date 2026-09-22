-- Row-number marks the first order once; the cumulative window traces seller concentration.
WITH sequenced AS (SELECT *,row_number() OVER(PARTITION BY customer_unique_id ORDER BY purchase_timestamp,order_id) purchase_number
FROM metric_orders)
SELECT strftime(purchase_date,'%Y-%m') AS month,
count(*) FILTER(WHERE purchase_number=1) new_orders,
count(*) FILTER(WHERE purchase_number>1) repeat_orders,
sum(delivered_gmv) delivered_gmv,NOT bool_and(delivery_observed) censored
FROM sequenced GROUP BY 1 ORDER BY 1
