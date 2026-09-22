select seller_id, seller_zip_code_prefix::integer as seller_zip_code_prefix, seller_city, seller_state, source_row, quality_rule
from {{ source('raw', 'sellers') }}
qualify row_number() over (partition by seller_id order by source_row) = 1
