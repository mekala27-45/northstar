select order_id from {{ ref('metric_orders') }} where not delivery_observed and delivered_gmv <> 0
