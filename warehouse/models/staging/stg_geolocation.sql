select geolocation_zip_code_prefix::integer as zip_code_prefix, geolocation_lat::double as latitude,
       geolocation_lng::double as longitude, geolocation_city as city, geolocation_state as state,
       source_row, quality_rule
from {{ source('raw', 'geolocation') }}
