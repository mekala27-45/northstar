select o.order_id from {{ ref('fact_orders') }} o
left join (select order_id, sum(price) as amount from {{ ref('fact_order_items') }} group by 1) i using (order_id)
where abs(o.item_value - coalesce(i.amount, 0)) > 0.000001
