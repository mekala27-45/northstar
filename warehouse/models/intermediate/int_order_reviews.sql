select order_id, avg(review_score)::double as review_score,
       string_agg(review_comment_message, ' | ' order by review_answer_timestamp) as review_text,
       count(*)::integer as review_count, max(review_answer_timestamp) as last_review_timestamp
from {{ ref('stg_order_reviews') }}
group by order_id
