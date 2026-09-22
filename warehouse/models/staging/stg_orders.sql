select order_id::varchar as order_id, customer_id::varchar as customer_id,
       order_status::varchar as order_status, order_purchase_timestamp::timestamp as order_purchase_timestamp,
       order_approved_at::timestamp as order_approved_at,
       order_delivered_carrier_date::timestamp as order_delivered_carrier_date,
       order_delivered_customer_date::timestamp as order_delivered_customer_date,
       order_estimated_delivery_date::timestamp as order_estimated_delivery_date,
       source_row, quality_rule
from {{ source('raw', 'orders') }}
qualify row_number() over (partition by order_id order by source_row) = 1
