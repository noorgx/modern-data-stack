# Modern Data Stack: Shopify, Stripe, HubSpot, GA4 into one warehouse

Showcase project (not client work). A growing online shop's four SaaS tools loaded into one warehouse, modeled as a tested star schema, orchestrated as one asset graph, and served to Power BI with per-team row-level security.

- **Load:** dlt, 1,031,960 rows from 4 sources, incremental after the first run, 0 duplicates.
- **Reconcile:** Polars, 99.78% of Shopify orders matched to Stripe charges.
- **Model:** dbt, 27 models, 61 data tests + 2 unit tests, 13 s full refresh.
- **Orchestrate:** Dagster, 42 assets, 70 checks per run.
- **Serve:** Power BI, 11 tables, 25 measures, 1 dynamic RLS role.

Stack: dlt · Polars · dbt 1.12 · Dagster 1.13 · Snowflake (DuckDB locally and in CI) · Power BI (TMDL, DAX, RLS)

Data: a seeded synthetic universe (labeled as such) served through the real API contracts of Shopify Admin, Stripe, HubSpot CRM v3 and GA4 Data API. Pointing the loaders at real accounts is a base URL and a token.

![Lineage from API to mart](docs/screenshots/01-lineage.png)

## Results (250,000 orders, laptop)

| What | Number |
|---|---|
| First load | Shopify 706,422 rows in 932 s (1,215 calls at the real 2 calls/s limit, 514 throttled and retried); Stripe 248,003 rows in 122 s; HubSpot 36,040 in 11 s (past the 10,000-result search cap); GA4 41,495 in 10 s |
| Load a week later | incremental only: Shopify 21,370 rows in 6 s, Stripe 5,849 in 2.3 s, HubSpot 536, GA4 538; 0 duplicates |
| Reconciliation (Polars) | 247,883 rows in 2.3 s: 99.78% matched; 258 amount mismatches, 277 missing charges, 984 orphan charges, 730 PayPal orders found |
| dbt build | 27 models, 1 snapshot, 3 seeds, 61 data tests + 2 unit tests, all passing, 13 s full refresh |
| Marts | 246,899 orders ($25.2M), 412,661 order lines, 246,876 payments, 42,033 web-session rows, 62,407 customers |
| Dagster | 42 assets, 70 checks per run, 24 s for the hourly incremental run at full scale (dbt tests, freshness, reconciliation match rate); hourly schedule |
| Power BI model | 11 tables, 25 measures, 10 relationships, 1 dynamic RLS role; Tabular Editor BPA: 0 issues on Microsoft's 71 rules |
| Tests | 5 unit, 6 RLS (each person's view checked against the marts), CI runs the whole graph twice |

## What testing found

1. **Search cap.** HubSpot search stops at 10,000 results; the loader restarts its window past the cap (36,040 rows loaded).
2. **Rate limit.** At Shopify's real 2 calls/s limit, 514 of 1,215 calls were throttled and retried.
3. **Reconciliation gaps.** 258 amount mismatches, 277 missing charges, 984 orphan charges and 730 PayPal orders found among 247,883 rows.

## How it works

- **Load (dlt):** one source per tool, each following its API's paging (Shopify Link cursors, Stripe `starting_after`,
  HubSpot search `after` with a window restart at 10,000, GA4 offset). Incremental cursors, merge on primary key,
  429 / Retry-After handled. Same code loads Snowflake.
- **Reconcile (Polars):** every Stripe-paid Shopify order should have one charge of the same amount; a blocking asset
  check stops the run below 99%.
- **Model (dbt):** staging, intermediate (identity by email, USD, channel grouping), marts by area (core, marketing,
  finance, sales, security). Incremental fct_orders, SCD2 snapshot of deals, enforced contracts, unit tests and business
  tests (lines add up, GA4 within 2% of Shopify, every region visible to someone).
- **Orchestrate (Dagster):** dlt asset keys match dbt sources, so lineage runs from API to mart; dbt tests are asset checks.
- **Serve (Power BI):** TMDL generated from a spec (CI fails on drift); one role maps the sign-in to team and region.

Who sees what (Power BI role `Team access`):

| Person | Orders | Web sessions | Deals | Payments |
|---|---|---|---|---|
| Leadership | all regions | all | all | yes |
| Finance | all regions | no | no | yes |
| Marketing | all regions | all | no | no |
| Sales rep (EU) | EU | no | EU | no |
| Regional manager (EU) | EU | EU | EU | no |

## Screenshots

<!-- gallery:screenshots:start -->
9 screenshots from local runs (showcase, not client data).

<table>
<tr><td width="50%" valign="top"><a href="docs/screenshots/01-lineage.png"><img src="docs/screenshots/01-lineage.png" alt="Lineage from API to mart"></a><br><sub>Lineage from API to mart</sub></td><td width="50%" valign="top"><a href="docs/screenshots/02-run.png"><img src="docs/screenshots/02-run.png" alt="Hourly run at full scale: 41 assets, 70 checks, 24 s"></a><br><sub>Hourly run at full scale: 41 assets, 70 checks, 24 s</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/03-reconciliation.png"><img src="docs/screenshots/03-reconciliation.png" alt="Reconciliation asset: 247,883 rows and every outcome counted"></a><br><sub>Reconciliation asset: 247,883 rows and every outcome counted</sub></td><td width="50%" valign="top"><a href="docs/screenshots/04-checks.png"><img src="docs/screenshots/04-checks.png" alt="dbt tests as blocking Dagster checks on fct_orders"></a><br><sub>dbt tests as blocking Dagster checks on fct_orders</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/05-catalog.png"><img src="docs/screenshots/05-catalog.png" alt="Asset catalog: every table described, all materialized"></a><br><sub>Asset catalog: every table described, all materialized</sub></td><td width="50%" valign="top"><a href="docs/screenshots/06-dbt-model.png"><img src="docs/screenshots/06-dbt-model.png" alt="dbt docs: fct_orders columns, types and tests"></a><br><sub>dbt docs: fct_orders columns, types and tests</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/07-dbt-dag.png"><img src="docs/screenshots/07-dbt-dag.png" alt="dbt lineage: sources, staging, marts, snapshot, business tests"></a><br><sub>dbt lineage: sources, staging, marts, snapshot, business tests</sub></td><td width="50%" valign="top"><a href="docs/screenshots/08-api-contracts.png"><img src="docs/screenshots/08-api-contracts.png" alt="The 4 API contracts the loaders run against"></a><br><sub>The 4 API contracts the loaders run against</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/09-mart-data.png"><img src="docs/screenshots/09-mart-data.png" alt="Mart data: channel performance, Shopify vs GA4, 23 ms"></a><br><sub>Mart data: channel performance, Shopify vs GA4, 23 ms</sub></td></tr>
</table>
<!-- gallery:screenshots:end -->

## Architecture

<!-- gallery:architecture:start -->
Nine draw.io diagrams; source in `docs/diagrams/architecture.drawio`. Click for full size.

<table>
<tr><td width="33%" valign="top"><a href="docs/diagrams/1-context.png"><img src="docs/diagrams/1-context.png" alt="1. System context"></a><br><sub>1. System context</sub></td><td width="33%" valign="top"><a href="docs/diagrams/2-containers.png"><img src="docs/diagrams/2-containers.png" alt="2. Containers"></a><br><sub>2. Containers</sub></td><td width="33%" valign="top"><a href="docs/diagrams/3-deployment.png"><img src="docs/diagrams/3-deployment.png" alt="3. Deployment"></a><br><sub>3. Deployment</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/4-data-flow.png"><img src="docs/diagrams/4-data-flow.png" alt="4. Data flow"></a><br><sub>4. Data flow</sub></td><td width="33%" valign="top"><a href="docs/diagrams/5-sequence.png"><img src="docs/diagrams/5-sequence.png" alt="5. Sequence"></a><br><sub>5. Sequence</sub></td><td width="33%" valign="top"><a href="docs/diagrams/6-use-cases.png"><img src="docs/diagrams/6-use-cases.png" alt="6. Use cases"></a><br><sub>6. Use cases</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/7-modules.png"><img src="docs/diagrams/7-modules.png" alt="7. Modules"></a><br><sub>7. Modules</sub></td><td width="33%" valign="top"><a href="docs/diagrams/8-data-model.png"><img src="docs/diagrams/8-data-model.png" alt="8. ERD"></a><br><sub>8. ERD</sub></td><td width="33%" valign="top"><a href="docs/diagrams/9-state-machines.png"><img src="docs/diagrams/9-state-machines.png" alt="9. State machine"></a><br><sub>9. State machine</sub></td></tr>
</table>
<!-- gallery:architecture:end -->

## Run it

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv -r pyproject.toml --extra test
python fake_saas/generate.py --orders 250000 --out data/universe
UNIVERSE=data/universe uvicorn fake_saas.server:app --port 8090 &
DAGSTER_HOME=$PWD/data/dagster_home dagster dev -m orchestration.definitions     # UI on :3000, Materialize all
python scripts/build_tmdl.py                                                     # regenerate the Power BI model
```
Full-scale numbers: `sh scripts/full_run.sh 250000`.

## Cloud version

Snowflake target. Cost (production estimate):

| Item | Monthly |
|---|---|
| Snowflake X-Small, ~1 h/day of loads + dbt (1 credit/h, ~$3/credit) | ~$90 |
| Snowflake storage, ~20 GB | ~$1 |
| Dagster+ Serverless (starter) or a $20 VM | $10 to $20 |
| Power BI Pro, 10 users | ~$140 |
| **Total** | **~$250** |

## Decisions

<!-- gallery:decisions:start -->
- [1. Extract and load with dlt, in code](docs/adr/0001-elt-with-dlt.md)
- [2. Snowflake in production, DuckDB for local runs and CI](docs/adr/0002-warehouse-duckdb-local-snowflake-prod.md)
- [3. Star schema, contracts, tests](docs/adr/0003-modeling.md)
- [4. Payment reconciliation in Polars](docs/adr/0004-reconciliation-in-polars.md)
- [5. Dagster software-defined assets](docs/adr/0005-orchestration-dagster.md)
- [6. Power BI: TMDL from a spec, one dynamic RLS role](docs/adr/0006-power-bi-security.md)
<!-- gallery:decisions:end -->

## Limits

- Data is synthetic, served through the real API contracts.
- Owner todos: Snowflake account (key-pair user), Power BI Pro / Fabric workspace, Shopify custom app token, Stripe restricted key, HubSpot private app token, GA4 service account. Rendering the report needs Power BI Desktop against Snowflake.
