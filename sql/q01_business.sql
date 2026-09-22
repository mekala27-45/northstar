-- Source coverage is separate from outcome maturity. Every day must meet the fixed count floor.
WITH amounts AS (SELECT purchase_date AS date,count(*) placed_orders,sum(delivered_gmv) delivered_gmv
 FROM metric_orders GROUP BY 1), weekly AS (
 SELECT date_trunc('week', d.date)::DATE AS week,
 bool_and(d.delivery_observed) fully_observed,count(*)=7 calendar_complete,
 min(coalesce(a.placed_orders,0)) minimum_daily_orders,sum(coalesce(a.placed_orders,0)) placed_orders,
 sum(coalesce(a.delivered_gmv,0)) observed_gmv
 FROM dim_date d LEFT JOIN amounts a USING(date) GROUP BY 1), flags AS (
 SELECT *,fully_observed AND calendar_complete AND minimum_daily_orders>=10 comparable
 FROM weekly)
SELECT week::VARCHAR AS week,CASE WHEN comparable THEN observed_gmv END delivered_gmv,
 CASE WHEN fully_observed THEN observed_gmv END observed_gmv,placed_orders,minimum_daily_orders,
 NOT fully_observed censored,minimum_daily_orders<10 source_sparse,calendar_complete,comparable,
 CASE WHEN NOT fully_observed THEN 'delivery_censored' WHEN NOT calendar_complete THEN 'partial_calendar'
 WHEN minimum_daily_orders<10 THEN 'sparse_source_coverage' ELSE 'comparable' END comparability_reason
FROM flags ORDER BY week
