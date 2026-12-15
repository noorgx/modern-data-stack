# 1. Extract and load with dlt, in code

Date: 2026-12-15. Status: accepted.

## Decision
- One dlt source per SaaS (Shopify, Stripe, HubSpot, GA4), written against each public API's paging contract:
  Shopify Link-header cursors, Stripe `starting_after`/`has_more`, HubSpot search `after` with the 10,000-result cap
  (restart from the last modified time), GA4 `runReport` offset/limit.
- Incremental cursors (`updated_at`, `created`, `lastmodifieddate`, report date with a 3-day re-read because GA4 data
  settles late) and `merge` on primary keys: overlaps and retries never duplicate rows.
- dlt's requests helper retries 429/5xx and honours `Retry-After` (Shopify's leaky bucket throttles at 2 calls/s).
- The same code loads DuckDB locally and Snowflake in production (`DESTINATION=snowflake`).

## Alternatives
- Airbyte / Fivetran: less code, but a running platform or a per-row bill; dlt runs inside Dagster with no extra service.
