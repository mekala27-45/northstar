select order_id, payment_sequential::integer as payment_sequential, payment_type,
       payment_installments::integer as payment_installments, payment_value::double as payment_value,
       source_row, quality_rule
from {{ source('raw', 'order_payments') }}
qualify row_number() over (partition by order_id, payment_sequential order by source_row) = 1
