-- Distinct categories avoid counting repeated products as independent basket evidence.
SELECT i.order_id,list(DISTINCT i.category ORDER BY i.category) categories,count(*) items
FROM fact_order_items i JOIN metric_orders o USING(order_id)
WHERE o.delivered_order GROUP BY i.order_id ORDER BY i.order_id
