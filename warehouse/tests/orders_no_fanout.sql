select order_id, count(*) as rows from {{ ref('fact_orders') }} group by 1 having count(*) <> 1
