# 2. Snowflake in production, DuckDB for local runs and CI

Date: 2026-12-15. Status: accepted.

## Decision
- dbt has two targets: `snowflake` (key-pair user, TRANSFORMER role, TRANSFORMING warehouse) and `duckdb`.
- SQL stays portable: dbt cross-database macros (`dateadd`, `datediff`, `date_trunc`) and small macros for the two
  differences we hit (`url_param`: regexp_substr vs regexp_extract; `int_key`: hash). dim_date uses a digits cross join,
  not generate_series / generator().
- CI and every number in the README run on DuckDB; Snowflake needs the owner's account (todo).
