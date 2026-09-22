-- Lag locates the exact point where outcome maturity changes.
WITH changes AS (SELECT date,delivery_observed,review_observed,repeat_observed,
LAG(delivery_observed) OVER (ORDER BY date) AS prior_delivery,
LAG(review_observed) OVER (ORDER BY date) AS prior_review,
LAG(repeat_observed) OVER (ORDER BY date) AS prior_repeat FROM dim_date)
SELECT * FROM changes WHERE delivery_observed IS DISTINCT FROM prior_delivery
OR review_observed IS DISTINCT FROM prior_review OR repeat_observed IS DISTINCT FROM prior_repeat ORDER BY date
