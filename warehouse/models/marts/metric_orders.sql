{{ config(materialized='view') }}
select *, case when delivery_observed and order_status='delivered' then item_value else 0 end as delivered_gmv,
       delivery_observed as eligible_order,
       delivery_observed and order_status='delivered' as delivered_order
from {{ ref('fact_orders') }}
