select review_id, order_id, review_score::double as review_score, review_comment_title,
       review_comment_message, review_creation_date::timestamp as review_creation_date,
       review_answer_timestamp::timestamp as review_answer_timestamp,
       review_id || ':' || order_id as review_key, source_row, quality_rule
from {{ source('raw', 'order_reviews') }}
qualify row_number() over (partition by review_id, order_id order by source_row) = 1
