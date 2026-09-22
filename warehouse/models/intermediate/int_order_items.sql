-- Aggregate independently before joining payment or review rows.
select order_id, sum(price)::double as item_value, sum(freight_value)::double as freight_value,
       count(*)::integer as item_count,
       first(seller_id order by order_item_id) as seller_id,
       first(p.product_category_name order by order_item_id) as product_category_name,
       sum(p.product_weight_g)::double as weight_g,
       max(p.product_length_cm) as length_cm, max(p.product_height_cm) as height_cm,
       max(p.product_width_cm) as width_cm
from {{ ref('stg_order_items') }} i
left join {{ ref('stg_products') }} p using (product_id)
group by order_id
