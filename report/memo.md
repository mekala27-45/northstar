# Chief executive memo

To: Chief Executive, Olist marketplace

Source: real_olist. As of 2018-10-17. Values in BRL.

## The answer

I recommend a measured delivery-reliability pilot before broad cross-sell spending. The latest comparable week, beginning 2018-08-20, delivered R$ 125,413; sparse source coverage and unobserved delivery outcomes are marked separately. lightgbm estimates late risk with heldout PR AUC 0.088 and calibration error 5.2%; 4 of 5 promotion gates pass. I would judge the pilot against delivered merchandise value and review outcomes on fully observed purchase cohorts.

## What is going well

3.1% of mature customers have repeated; the largest fifth of sellers accounts for 83.0% of delivered GMV. 3.0% of mature delivered customers repeat; BG/NBD holdout MAE is 0.013, versus 0.006 for predicting no repeat purchase. The warehouse lets us compare orders, items, payments and reviews without multiplying item values across joins. It retains recent cohorts so the missing delivery outcome is visible.

## What is going wrong

Late delivery is associated with -1.99 review stars after weighting; Portuguese text predicts the exact star rating with heldout macro F1 0.424. 90.0% of delivered baskets have one item and 99.2% contain one category; the rule screen retains 1 candidates for testing. The residual rule flags 79 daily metric observations; the largest materiality score occurs on 2017-11-24 in placed orders. Recent purchases have an incomplete delivery window. Calling that a sales collapse would mix an observation problem with a business problem.

## The recommendation, its cost and risk

I would start with the seller and route groups identified by the logistics scorecard. Use the descriptive seller scorecard to choose an operations review cohort. The late-risk candidate has not passed every promotion gate and stays in evaluation. Randomize a proactive delivery update among eligible orders. Keep the current customer experience as the control. Measure delivery complaints and reviews after their maturity windows, and retain the assigned group regardless of whether an update was delivered.

The dataset does not contain contact costs, staff capacity, gross margin or the cost of a failed promise. I would ask operations to price analyst time, message delivery and compensation before funding the pilot. Until those costs are supplied, I cannot state a defensible return on investment or spending ceiling. The principal risk is warning customers about an order that would have arrived on time. A second risk is moving attention away from customers with less history in the model.

## What would change my recommendation

ets was selected on the early folds; its mean backtest WAPE is 14.9%, with 37.5% measured interval coverage on untouched later folds. Its nominal coverage target is 90.0%. Do not use this interval as a calibrated planning band. I would change course if an adequately powered randomized pilot failed to improve review outcomes, or if its full cost exceeded the value of the observed benefit. Historical adjustment does not establish that changing a delivery warning changes customer satisfaction. The selected logistic inactivity model has heldout PR AUC 0.505 and calibration error 4.1%; 1,485 recently active sellers receive a current scorecard. The next decision requires experimental evidence and operating costs, not a more elaborate dashboard.

## Appendix: evidence behind each conclusion

### How is the business doing?

The latest comparable week, beginning 2018-08-20, delivered R$ 125,413; sparse source coverage and unobserved delivery outcomes are marked separately.

- What is the observed weekly value?: R$ 125,413 is the latest comparable week. Blank periods retain separate source-coverage and delivery-censoring flags.
- How has monthly delivered value changed?: Comparisons require at least 10 purchases each day, mature outcomes, and complete months.

Method: Delivered GMV equals delivered orders times average item value, at order grain. Weekly comparisons require a full calendar week, mature delivery outcomes, and at least 10 accepted purchases on every day. Monthly comparisons apply the same daily coverage rule and require at least one hundred orders in both periods. Excluded periods retain observed values and named reasons in the table.

Query:

```sql
-- Source coverage is separate from outcome maturity. Every day must meet the fixed count floor.
WITH amounts AS (SELECT purchase_date AS date,count(*) placed_orders,sum(delivered_gmv) delivered_gmv
 FROM metric_orders GROUP BY 1), weekly AS (
 SELECT date_trunc('week', d.date)::DATE AS week,
 bool_and(d.delivery_observed) fully_observed,count(*)=7 calendar_complete,
 min(coalesce(a.placed_orders,0)) minimum_daily_orders,sum(coalesce(a.placed_orders,0)) placed_orders,
 sum(coalesce(a.delivered_gmv,0)) observed_gmv
 FROM dim_date d LEFT JOIN amounts a USING(date) GROUP BY 1), flags AS (
 SELECT *,fully_observed AND calendar_complete AND minimum_daily_orders>=10 comparable
 FROM weekly)
SELECT week::VARCHAR AS week,CASE WHEN comparable THEN observed_gmv END delivered_gmv,
 CASE WHEN fully_observed THEN observed_gmv END observed_gmv,placed_orders,minimum_daily_orders,
 NOT fully_observed censored,minimum_daily_orders<10 source_sparse,calendar_complete,comparable,
 CASE WHEN NOT fully_observed THEN 'delivery_censored' WHEN NOT calendar_complete THEN 'partial_calendar'
 WHEN minimum_daily_orders<10 THEN 'sparse_source_coverage' ELSE 'comparable' END comparability_reason
FROM flags ORDER BY week

```

### Where does growth come from?

3.1% of mature customers have repeated; the largest fifth of sellers accounts for 83.0% of delivered GMV.

- How many customers are active at each cohort age?: Activity retention uses actual purchase months; late cohort ages remain unobserved.
- Does growth come from new or repeat orders?: Only 3.1% of mature customers have repeated.
- How many customers still await a second purchase?: Each row ends where its return observation window becomes incomplete.
- Which categories contribute delivered value?: The leading category is health_beauty, measured on mature delivery outcomes.
- How concentrated is seller contribution?: The largest fifth supplies 83.0% of mature GMV.

Method: First purchase is sequenced across all placed orders. Repeat rate uses customers with a mature repeat observation window. Cohorts show the survival share still waiting for a second purchase, which decreases with age; they do not force monthly active retention to decrease.

Query:

```sql
-- Row-number marks the first order once; the cumulative window traces seller concentration.
WITH sequenced AS (SELECT *,row_number() OVER(PARTITION BY customer_unique_id ORDER BY purchase_timestamp,order_id) purchase_number
FROM metric_orders)
SELECT strftime(purchase_date,'%Y-%m') AS month,
count(*) FILTER(WHERE purchase_number=1) new_orders,
count(*) FILTER(WHERE purchase_number>1) repeat_orders,
sum(delivered_gmv) delivered_gmv,NOT bool_and(delivery_observed) censored
FROM sequenced GROUP BY 1 ORDER BY 1

```

### Which customers matter most?

3.0% of mature delivered customers repeat; BG/NBD holdout MAE is 0.013, versus 0.006 for predicting no repeat purchase.

- Which customer groups are large enough to act on?: Only 3.0% have repeated in the mature delivered cohort.
- Does the purchase model calibrate on later customer behavior?: BG/NBD holdout MAE is 0.013; the no-repeat baseline is 0.006.

Method: RFM ranks customers in reproducible quintiles. BG/NBD fits repeat-day frequency, recency, and exposure before a calendar cutoff and predicts a later mature holdout. Gamma-Gamma estimates monetary value only for customers with repeat purchases. Calibration bins compare predicted and observed return counts; the value estimate is a holdout-period proxy, not lifetime profit.

Query:

```sql
-- NTILE uses a stable customer key to break ties and preserve reproducible quintiles.
WITH rfm AS (SELECT customer_unique_id,
date_diff('day',max(purchase_date),(SELECT max(date) FROM dim_date)) recency_days,
count(*) frequency,sum(delivered_gmv) monetary
FROM metric_orders WHERE delivered_order AND repeat_observed GROUP BY 1)
SELECT *,ntile(5) OVER(ORDER BY recency_days DESC,customer_unique_id) r_score,
ntile(5) OVER(ORDER BY frequency,customer_unique_id) f_score,
ntile(5) OVER(ORDER BY monetary,customer_unique_id) m_score
FROM rfm ORDER BY customer_unique_id

```

### Why are customers unhappy?

Late delivery is associated with -1.99 review stars after weighting; Portuguese text predicts the exact star rating with heldout macro F1 0.424.

- Which review associations survive adjustment?: The lateness coefficient is -2.00 stars, with seller-clustered intervals in the table.
- Does review text predict star ratings beyond a majority guess?: Heldout macro F1 is 0.424 for the exact-star text classifier.
- Where does the text classifier confuse ratings?: The confusion matrix scores 6,758 later, distinct review comments.

Method: A multivariate linear review model includes lateness, freight ratio, category, seller, payment type, installments, item value and distance. Intervals cluster by seller; coefficient comparisons use Benjamini-Hochberg adjustment. Propensity weighting uses pre-delivery variables with clipped overlap weights. The text classifier deduplicates exact comments, trains on early reviews, and evaluates later reviews. NMF topics use only low-score comments and retain their discovered terms.

Query:

```sql
-- Each order contributes one review outcome after its review observation window.
SELECT order_id,purchase_timestamp,seller_id,category,payment_type,installments,
item_value,freight_value,distance_km,weight_g,customer_state,seller_state,
is_late::INT is_late,review_score,review_text
FROM metric_orders WHERE delivered_order AND review_observed AND review_score IS NOT NULL
ORDER BY purchase_timestamp,order_id

```

### Will we hit next quarter?

ets was selected on the early folds; its mean backtest WAPE is 14.9%, with 37.5% measured interval coverage on untouched later folds.

- What range of delivered value should we plan for?: Measured coverage is 37.5%; the planning range is calibrated on earlier forecast errors.
- Which method earns its complexity?: ets is selected using only the early folds; lower WAPE is better.

Method: Weekly GMV and order forecasts compare naive, seasonal naive, moving average, damped ETS, and a recursive LightGBM model over eight rolling origins. Each origin predicts four weeks. The first half selects the model and calibrates absolute residual intervals; later folds measure coverage. Only complete, delivery-mature calendar weeks meeting the minimum daily source-coverage rule enter training.

Query:

```sql
-- Source coverage is separate from outcome maturity. Every day must meet the fixed count floor.
WITH amounts AS (SELECT purchase_date AS date,count(*) placed_orders,sum(delivered_gmv) delivered_gmv
 FROM metric_orders GROUP BY 1), weekly AS (
 SELECT date_trunc('week', d.date)::DATE AS week,
 bool_and(d.delivery_observed) fully_observed,count(*)=7 calendar_complete,
 min(coalesce(a.placed_orders,0)) minimum_daily_orders,sum(coalesce(a.placed_orders,0)) placed_orders,
 sum(coalesce(a.delivered_gmv,0)) observed_gmv
 FROM dim_date d LEFT JOIN amounts a USING(date) GROUP BY 1), flags AS (
 SELECT *,fully_observed AND calendar_complete AND minimum_daily_orders>=10 comparable
 FROM weekly)
SELECT week::VARCHAR AS week,CASE WHEN comparable THEN observed_gmv END delivered_gmv,
 CASE WHEN fully_observed THEN observed_gmv END observed_gmv,placed_orders,minimum_daily_orders,
 NOT fully_observed censored,minimum_daily_orders<10 source_sparse,calendar_complete,comparable,
 CASE WHEN NOT fully_observed THEN 'delivery_censored' WHEN NOT calendar_complete THEN 'partial_calendar'
 WHEN minimum_daily_orders<10 THEN 'sparse_source_coverage' ELSE 'comparable' END comparability_reason
FROM flags ORDER BY week

```

### What should we fix in logistics?

lightgbm estimates late risk with heldout PR AUC 0.088 and calibration error 5.2%; 4 of 5 promotion gates pass.

- Does purchase-time information improve late-risk estimates?: The selected lightgbm has Brier 0.0365; lower is better.
- Can operations trust the risk probabilities?: Expected calibration error on the final period is 5.2%.
- Where are delivered orders most often late?: AL has the largest observed state late rate, 21.4%.
- Which seller-to-customer routes need attention?: Routes with fewer than ten mature delivered orders are suppressed.
- Which signals move the candidate model?: numeric__promised_days has the largest average contribution among the sampled heldout orders.

Method: Base rate, logistic regression, and LightGBM use chronological training, calibration, and test periods. Outcome labels must have arrived before the next partition starts. Seller history includes only prior completed deliveries. Platt scaling uses the calibration partition. Candidate selection uses calibration Brier; reported quality comes from the final partition. TreeSHAP explains the LightGBM candidate in raw log-odds space.

Query:

```sql
-- Aggregate only observable delivered outcomes; geography is an order-grain grouping.
SELECT customer_state,count(*) orders,avg(is_late::INT) late_rate,
avg(delivery_days) mean_delivery_days,avg(date_diff('day',estimated_date,delivered_date)) mean_delay_days
FROM metric_orders WHERE delivered_order GROUP BY 1 ORDER BY late_rate DESC

```

### What sells together?

90.0% of delivered baskets have one item and 99.2% contain one category; the rule screen retains 1 candidates for testing.

- How much cross-category evidence exists?: 99.2% of baskets contain only one category.

Method: Apriori mines distinct category sets per mature delivered order. Rules require a minimum observed support, positive lift above independence, and directional confidence. Candidates are descriptive associations, not evidence that displaying a recommendation increases sales.

Query:

```sql
-- Distinct categories avoid counting repeated products as independent basket evidence.
SELECT i.order_id,list(DISTINCT i.category ORDER BY i.category) categories,count(*) items
FROM fact_order_items i JOIN metric_orders o USING(order_id)
WHERE o.delivered_order GROUP BY i.order_id ORDER BY i.order_id

```

### What is unusual this week?

The residual rule flags 79 daily metric observations; the largest materiality score occurs on 2017-11-24 in placed orders.

- Which demand movements exceed normal weekly seasonality?: The largest ranked anomaly is 2017-11-24; dates are selected by the rule, not a holiday list.
- Where is delivered value unusual after maturity filtering?: The visible blank tail reflects unobserved delivery outcomes.

Method: Robust STL separates weekly seasonality on log-transformed daily series. Median absolute deviation standardizes residuals; an absolute residual score of four flags candidates. Published anomaly candidates must belong to a complete, delivery-mature week meeting the daily source-coverage rule. PELT detects level shifts using an explicit variance-scaled penalty. Each flag retains its source query; materiality is absolute BRL deviation, with order deviations valued at observed average order value.

Query:

```sql
-- Calendar left join distinguishes a genuine zero from a missing day; maturity is explicit.
WITH daily AS (SELECT purchase_date AS date,count(*) placed_orders,sum(delivered_gmv) delivered_gmv
FROM metric_orders GROUP BY 1)
SELECT d.date::VARCHAR AS date,coalesce(a.placed_orders,0) placed_orders,
CASE WHEN d.delivery_observed THEN coalesce(a.delivered_gmv,0) END delivered_gmv,
NOT d.delivery_observed censored
FROM dim_date d LEFT JOIN daily a USING(date) ORDER BY d.date

```

### Which sellers are at risk?

The selected logistic inactivity model has heldout PR AUC 0.505 and calibration error 4.1%; 1,485 recently active sellers receive a current scorecard.

- Which active sellers merit a closer review?: Current ranking covers 1,485 active sellers; investigate causes before intervention.
- Does seller risk match later inactivity?: Heldout expected calibration error is 4.1%.

Method: Monthly snapshots predict no orders in the following quarter among sellers active in the preceding quarter. Features are calculated from information available at each snapshot. Delivery and review guardrails require their historical maturity windows. Training labels arrive before calibration starts, and calibration labels arrive before test starts. The final holdout measures calibrated base-rate, logistic and LightGBM predictions.

Query:

```sql
-- Ranking exposes seller contribution and guardrails without item/payment fan-out.
WITH seller AS (SELECT seller_id,sum(delivered_gmv) delivered_gmv,
avg(is_late::INT) FILTER(WHERE delivered_order) late_rate,
avg(review_score) FILTER(WHERE review_observed) review_score,
avg((order_status='canceled')::INT) FILTER(WHERE eligible_order) cancellation_rate,
count(*) orders FROM metric_orders GROUP BY 1)
SELECT *,dense_rank() OVER(ORDER BY delivered_gmv DESC) gmv_rank FROM seller ORDER BY gmv_rank

```


