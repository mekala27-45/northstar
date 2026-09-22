select o.order_id from {{ ref('fact_orders') }} o
left join (select order_id, sum(payment_value) as amount from {{ ref('fact_payments') }} group by 1) p using (order_id)
where abs(o.payment_value - coalesce(p.amount, 0)) > 0.000001
