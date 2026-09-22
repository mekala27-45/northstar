select max(purchase_date) as latest from {{ ref('fact_orders') }}
having max(purchase_date) <> '{{ var("as_of") }}'::date
