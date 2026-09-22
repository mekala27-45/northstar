select customer_id, customer_unique_id, customer_zip_code_prefix::integer as customer_zip_code_prefix,
       customer_city, customer_state, source_row, quality_rule
from {{ source('raw', 'customers') }}
qualify row_number() over (partition by customer_id order by source_row) = 1
