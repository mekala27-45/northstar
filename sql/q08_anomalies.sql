-- Calendar left join distinguishes a genuine zero from a missing day; maturity is explicit.
WITH daily AS (SELECT purchase_date AS date,count(*) placed_orders,sum(delivered_gmv) delivered_gmv
FROM metric_orders GROUP BY 1)
SELECT d.date::VARCHAR AS date,coalesce(a.placed_orders,0) placed_orders,
CASE WHEN d.delivery_observed THEN coalesce(a.delivered_gmv,0) END delivered_gmv,
NOT d.delivery_observed censored
FROM dim_date d LEFT JOIN daily a USING(date) ORDER BY d.date
