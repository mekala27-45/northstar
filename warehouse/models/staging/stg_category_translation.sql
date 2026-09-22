select product_category_name, product_category_name_english, source_row, quality_rule
from {{ source('raw', 'category_translation') }}
qualify row_number() over (partition by product_category_name order by source_row) = 1
