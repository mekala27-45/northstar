-- Ranking after governed aggregation preserves order grain.
WITH state_value AS (SELECT customer_state,SUM(delivered_gmv) AS value FROM metric_orders GROUP BY 1)
SELECT *,DENSE_RANK() OVER (ORDER BY value DESC) AS value_rank FROM state_value ORDER BY value_rank
