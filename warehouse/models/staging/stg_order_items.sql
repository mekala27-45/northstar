select order_id, order_item_id::integer as order_item_id, product_id, seller_id,
       shipping_limit_date::timestamp as shipping_limit_date, price::double as price,
       freight_value::double as freight_value, source_row, quality_rule
from {{ source('raw', 'order_items') }}
qualify row_number() over (partition by order_id, order_item_id order by source_row) = 1
