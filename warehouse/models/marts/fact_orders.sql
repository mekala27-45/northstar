select o.order_id, o.customer_id, c.customer_unique_id,
       o.order_purchase_timestamp::date as purchase_date,
       o.order_purchase_timestamp as purchase_timestamp,
       o.order_delivered_customer_date::date as delivered_date,
       o.order_estimated_delivery_date::date as estimated_date,
       o.order_status, c.customer_state, coalesce(s.seller_state, 'unknown') as seller_state,
       coalesce(t.product_category_name_english, i.product_category_name, 'unknown') as category,
       coalesce(i.item_value, 0)::double as item_value, coalesce(i.freight_value, 0)::double as freight_value,
       coalesce(p.payment_value, 0)::double as payment_value, r.review_score, r.review_text,
       date_diff('second', o.order_purchase_timestamp, o.order_delivered_customer_date) / 86400.0 as delivery_days,
       case when o.order_status='delivered' and o.order_delivered_customer_date is not null
            then o.order_delivered_customer_date::date > o.order_estimated_delivery_date::date else null end as is_late,
       d.delivery_observed, d.review_observed, d.repeat_observed,
       i.weight_g, i.length_cm, i.height_cm, i.width_cm,
       -- Haversine distance between cleaned zip prefix centroids. Missing coordinates stay unknown.
       case when c.latitude is null or c.longitude is null or s.latitude is null or s.longitude is null
       then null else 6371 * 2 * asin(sqrt(least(1.0,
          pow(sin(radians(c.latitude - s.latitude) / 2), 2) + cos(radians(c.latitude)) * cos(radians(s.latitude)) *
          pow(sin(radians(c.longitude - s.longitude) / 2), 2)))) end as distance_km,
       i.seller_id, coalesce(p.payment_type, 'not_defined') as payment_type,
       coalesce(p.installments, 0)::integer as installments, coalesce(i.item_count, 0)::integer as item_count,
       coalesce(p.payment_count, 0)::integer as payment_count, coalesce(r.review_count, 0)::integer as review_count,
       d.month_comparable, o.quality_rule
from {{ ref('stg_orders') }} o
join {{ ref('dim_customer') }} c using (customer_id)
join {{ ref('dim_date') }} d on o.order_purchase_timestamp::date = d.date
left join {{ ref('int_order_items') }} i using (order_id)
left join {{ ref('int_order_payments') }} p using (order_id)
left join {{ ref('int_order_reviews') }} r using (order_id)
left join {{ ref('dim_seller') }} s using (seller_id)
left join {{ ref('stg_category_translation') }} t on i.product_category_name = t.product_category_name
