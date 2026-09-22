select order_id, sum(payment_value)::double as payment_value,
       first(payment_type order by payment_value desc, payment_sequential) as payment_type,
       first(payment_installments order by payment_value desc, payment_sequential)::integer as installments,
       count(*)::integer as payment_count
from {{ ref('stg_order_payments') }}
group by order_id
