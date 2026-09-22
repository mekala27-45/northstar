select product_id, product_category_name, product_name_lenght::integer as product_name_length,
       product_description_lenght::integer as product_description_length, product_photos_qty::integer as product_photos_qty,
       product_weight_g::double as product_weight_g, product_length_cm::double as product_length_cm,
       product_height_cm::double as product_height_cm, product_width_cm::double as product_width_cm,
       source_row, quality_rule
from {{ source('raw', 'products') }}
qualify row_number() over (partition by product_id order by source_row) = 1
