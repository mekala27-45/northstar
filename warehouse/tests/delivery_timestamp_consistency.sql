select order_id from {{ ref('fact_orders') }}
where delivery_days < 0 or (order_status='delivered' and delivered_date is null)
