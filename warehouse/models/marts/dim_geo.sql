select zip_code_prefix, avg(latitude) as latitude, avg(longitude) as longitude,
       first(state order by source_row) as state, count(*) as coordinate_samples
from {{ ref('stg_geolocation') }}
group by zip_code_prefix
