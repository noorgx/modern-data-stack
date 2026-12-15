# 3. Star schema, contracts, tests

Date: 2026-12-15. Status: accepted.

## Decision
- staging (1:1 with sources, renamed and typed) -> intermediate (identity by email, USD, channel) -> marts by area:
  core (dim_date, dim_customer, dim_product, dim_channel, fct_orders, fct_order_lines), marketing, finance, sales, security.
- fct_orders is incremental (delete+insert on updated_at), so refunds and fulfilment updates reprocess only changed orders.
- HubSpot deals get an SCD2 snapshot (timestamp strategy); fct_deal_stage_history measures time in stage.
- Dimensions have enforced contracts. Tests: keys, relationships, accepted values, 2 dbt unit tests (UTM parsing,
  channel grouping and USD math) and 4 business tests: lines add up to subtotals, reconciliation >= 99%, GA4 revenue
  within 2% of Shopify per month, every sales region visible to someone in Power BI.
