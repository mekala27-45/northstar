select i.*, p.category, i.order_id || ':' || i.order_item_id::varchar as item_key
from {{ ref('stg_order_items') }} i
join {{ ref('dim_product') }} p using (product_id)
