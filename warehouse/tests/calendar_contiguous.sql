select count(*) as actual from {{ ref('dim_date') }}
having count(*) <> date_diff('day', min(date), max(date)) + 1
