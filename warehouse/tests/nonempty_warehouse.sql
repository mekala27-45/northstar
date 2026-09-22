select count(*) as actual from {{ ref('fact_orders') }} having count(*) = 0
