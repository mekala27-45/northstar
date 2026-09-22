# Power BI measures

Import the governed metric_orders extract. Amounts are in BRL.

## delivered_gmv

Item value of delivered orders with a fully observed delivery window, in BRL.

```dax
delivered_gmv = SUM(metric_orders[delivered_gmv])
```

## orders

Accepted orders purchased in the selected period, including immature orders.

```dax
orders = COUNTROWS(metric_orders)
```

## eligible_orders

Orders whose purchase date has a fully observed delivery window.

```dax
eligible_orders = CALCULATE(COUNTROWS(metric_orders), metric_orders[delivery_observed] = TRUE())
```

## delivered_orders

Delivered orders with a fully observed delivery window.

```dax
delivered_orders = CALCULATE(COUNTROWS(metric_orders), metric_orders[delivered_order] = TRUE())
```

## average_order_value

Delivered GMV divided by mature delivered orders, in BRL.

```dax
average_order_value = DIVIDE([delivered_gmv], [delivered_orders])
```

## customers

Distinct anonymized customers purchasing in the selected period.

```dax
customers = DISTINCTCOUNT(metric_orders[customer_unique_id])
```

## delivered_customers

Distinct customers with a mature delivered order.

```dax
delivered_customers = CALCULATE(DISTINCTCOUNT(metric_orders[customer_unique_id]), metric_orders[delivered_order] = TRUE())
```

## orders_per_customer

Mature delivered orders per customer with a mature delivered order.

```dax
orders_per_customer = DIVIDE([delivered_orders], [delivered_customers])
```

## item_value

Item value on all accepted orders, independent of outcome, in BRL.

```dax
item_value = SUM(metric_orders[item_value])
```

## freight_value

Freight value on all accepted orders, in BRL.

```dax
freight_value = SUM(metric_orders[freight_value])
```

## payment_value

Sum of payments aggregated before joining to orders, in BRL.

```dax
payment_value = SUM(metric_orders[payment_value])
```

## freight_ratio

Freight divided by item value on mature delivered orders.

```dax
freight_ratio = DIVIDE(CALCULATE(SUM(metric_orders[freight_value]), metric_orders[delivered_order] = TRUE()), [delivered_gmv])
```

## cancellation_rate

Canceled orders divided by all delivery-mature orders.

```dax
cancellation_rate = DIVIDE(CALCULATE(COUNTROWS(metric_orders), metric_orders[delivery_observed] = TRUE(), metric_orders[order_status] = "canceled"), [eligible_orders])
```

## late_rate

Mature delivered orders after the estimated delivery date divided by mature delivered orders with timing observed.

```dax
late_rate = DIVIDE(CALCULATE(COUNTROWS(metric_orders), metric_orders[delivered_order] = TRUE(), metric_orders[is_late] = TRUE()), CALCULATE(COUNTROWS(metric_orders), metric_orders[delivered_order] = TRUE(), NOT ISBLANK(metric_orders[is_late])))
```

## on_time_rate

Mature delivered orders on or before the estimated date divided by mature delivered orders with timing observed.

```dax
on_time_rate = 1 - [late_rate]
```

## average_review_score

Mean per-order review score after the review observation window.

```dax
average_review_score = CALCULATE(AVERAGE(metric_orders[review_score]), metric_orders[review_observed] = TRUE())
```

## reviewed_orders

Orders with a review score after the review observation window.

```dax
reviewed_orders = CALCULATE(COUNT(metric_orders[review_score]), metric_orders[review_observed] = TRUE())
```

## low_review_rate

Mature reviewed orders with score at most two divided by mature reviewed orders.

```dax
low_review_rate = DIVIDE(CALCULATE(COUNTROWS(metric_orders), metric_orders[review_observed] = TRUE(), metric_orders[review_score] <= 2, NOT ISBLANK(metric_orders[review_score])), [reviewed_orders])
```

## average_delivery_days

Mean elapsed days from purchase timestamp to delivery date for mature delivered orders.

```dax
average_delivery_days = CALCULATE(AVERAGE(metric_orders[delivery_days]), metric_orders[delivered_order] = TRUE())
```

## canceled_orders

Number of canceled orders after the delivery window.

```dax
canceled_orders = CALCULATE(COUNTROWS(metric_orders), metric_orders[delivery_observed] = TRUE(), metric_orders[order_status] = "canceled")
```

## late_orders

Number of late delivered orders after the delivery window.

```dax
late_orders = CALCULATE(COUNTROWS(metric_orders), metric_orders[delivered_order] = TRUE(), metric_orders[is_late] = TRUE())
```

## review_coverage

Share of review-mature orders with at least one review.

```dax
review_coverage = DIVIDE([reviewed_orders], CALCULATE(COUNTROWS(metric_orders), metric_orders[review_observed] = TRUE()))
```

## credit_card_share

Share of orders whose largest payment is a credit card payment.

```dax
credit_card_share = DIVIDE(CALCULATE(COUNTROWS(metric_orders), metric_orders[payment_type] = "credit_card"), [orders])
```

## average_installments

Mean largest-payment installment count per order.

```dax
average_installments = AVERAGE(metric_orders[installments])
```
