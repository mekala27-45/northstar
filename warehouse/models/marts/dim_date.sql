with calendar as (
    select unnest(generate_series((select min(order_purchase_timestamp)::date from {{ ref('stg_orders') }}),
                                 '{{ var("as_of") }}'::date, interval '1 day'))::date as date
), monthly as (
    select date_trunc('month', order_purchase_timestamp)::date as month, count(*) as monthly_orders
    from {{ ref('stg_orders') }} group by 1
)
select c.date, date_trunc('week', c.date)::date as week, date_trunc('month', c.date)::date as month,
       year(c.date)::integer as year, month(c.date)::integer as month_number,
       dayofweek(c.date)::integer as day_of_week,
       c.date <= '{{ var("as_of") }}'::date - {{ var('delivery_days') }} as delivery_observed,
       c.date <= '{{ var("as_of") }}'::date - {{ var('review_days') }} as review_observed,
       c.date <= '{{ var("as_of") }}'::date - {{ var('repeat_days') }} as repeat_observed,
       '{{ var("as_of") }}'::date as as_of,
       coalesce(m.monthly_orders, 0) as monthly_orders,
       coalesce(m.monthly_orders, 0) >= {{ var('sparse_month_min_orders') }} as month_comparable
from calendar c left join monthly m on date_trunc('month', c.date)::date = m.month
