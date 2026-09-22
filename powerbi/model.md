# Power BI model

Import the star schema CSV or Parquet extracts. Mark dim_date[date] as the date table.
Use one-to-many, single-direction relationships from dim_customer[customer_id],
dim_seller[seller_id], dim_product[product_id], and dim_date[date] to their matching
fact keys. Date joins fact_orders[purchase_date]; do not activate a second delivery-date
relationship without a USERELATIONSHIP measure. fact_orders[order_id] joins items,
payments and reviews. metric_orders is an alternate order-grain reporting table;
relate dimensions to it and do not join it to fact_orders.

Apply theme.json. Build overview, growth, logistics and customers pages from these
extracts, then save the native project in this folder from Power BI Desktop.
The native report project is not generated or claimed as verified by the pipeline.
