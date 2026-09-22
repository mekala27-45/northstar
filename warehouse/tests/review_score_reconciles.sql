select o.order_id from {{ ref('fact_orders') }} o
left join (select order_id, avg(review_score) as score from {{ ref('fact_reviews') }} group by 1) r using (order_id)
where o.review_score is distinct from r.score
