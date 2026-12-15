# 5. Dagster software-defined assets

Date: 2026-12-15. Status: accepted.

## Decision
- dlt resources, the Polars asset and every dbt model are assets in one graph. dlt asset keys are [source, table],
  the same keys dagster-dbt gives `source()`, so lineage is exact from API to mart.
- dbt tests appear as asset checks; freshness checks on raw assets (6 h); hourly schedule.
- DuckDB allows one writer process: the job runs in-process locally and with the multiprocess executor on Snowflake.
