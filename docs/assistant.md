# The question interface

The offline grammar supports one metric, optionally grouped by state, seller state,
category, seller, payment type, day, week or month. A Brazilian state and historical
year can filter the query. Top and bottom rankings require a dimension. Two years
produce a time comparison. Unsupported wording asks for clarification; absent business
facts such as profit or contact details are refused.

The server reads metric SQL from the warehouse catalog. The browser fallback uses
the exported catalog and a separate JavaScript implementation. Both paths show SQL.
Only server requests enter the durable query audit. The assistant never uses the log
as a data source, and question logs are outside the allow list.

Every SQL expression passes an AST validator. File readers, remote scans, extension
loading, system introspection, cross-database tables and multiple statements are
rejected. The server then opens a read-only connection with external access disabled.
It applies bounded rows and a query timer. This is a public analytical demonstration,
not a multi-tenant security boundary.

The golden cases contain separately authored expected queries against order-grain
facts. Results are compared numerically within a stated tolerance. Refusal, ambiguity
and injection cases check the exact outcome class. External provider accuracy is
unavailable until its own recorded evaluation runs. The LiteLLM path defaults to a
zero spend ceiling and does not dispatch requests without configuration.
