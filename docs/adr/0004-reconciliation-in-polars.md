# 4. Payment reconciliation in Polars

Date: 2026-12-15. Status: accepted.

## Decision
- A Dagster asset joins Shopify orders to Stripe charges in Polars (full outer join on the order id in charge metadata)
  and labels each row: matched, amount_mismatch, missing_charge, orphan_charge, other_gateway.
- The result is loaded with dlt (same path to DuckDB or Snowflake) and exposed by dbt (fct_payments, monthly mart).
- A blocking asset check fails the run below a 99% match rate, before dbt publishes anything.

## Why Polars here
Row-level matching with several outcomes reads better as a dataframe step than as SQL, and runs in ~1 s for 250k orders.
