-- Each order contributes one review outcome after its review observation window.
SELECT order_id,purchase_timestamp,seller_id,category,payment_type,installments,
item_value,freight_value,distance_km,weight_g,customer_state,seller_state,
is_late::INT is_late,review_score,review_text
FROM metric_orders WHERE delivered_order AND review_observed AND review_score IS NOT NULL
ORDER BY purchase_timestamp,order_id
