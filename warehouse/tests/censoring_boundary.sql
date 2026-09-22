select date from {{ ref('dim_date') }}
where delivery_observed <> (date <= as_of - {{ var('delivery_days') }})
   or review_observed <> (date <= as_of - {{ var('review_days') }})
   or repeat_observed <> (date <= as_of - {{ var('repeat_days') }})
