# Modern Data Stack: Shopify, Stripe, HubSpot, GA4 into one warehouse

Showcase project (not client work). A growing online shop's four SaaS tools loaded into one warehouse, modeled as a
tested star schema, orchestrated as one asset graph, and served to Power BI with per-team row-level security.

dlt · Polars · dbt 1.12 · Dagster 1.13 · Snowflake (DuckDB locally and in CI) · Power BI (TMDL, DAX, RLS)

![Lineage from API to mart](docs/screenshots/01-lineage.png)

Data: a seeded synthetic universe (labeled as such) served through the real API contracts of Shopify Admin, Stripe,
HubSpot CRM v3 and GA4 Data API. Pointing the loaders at real accounts is a base URL and a token.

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

## Who sees what (Power BI role `Team access`)
| Person | Orders | Web sessions | Deals | Payments |
|---|---|---|---|---|
| Leadership | all regions | all | all | yes |
| Finance | all regions | no | no | yes |
| Marketing | all regions | all | no | no |
| Sales rep (EU) | EU | no | EU | no |
| Regional manager (EU) | EU | EU | EU | no |

## Screenshots
| | |
|---|---|
| ![Run](docs/screenshots/02-run.png) **Hourly run at full scale:** 41 assets, 70 checks, 24 s | ![Reconciliation](docs/screenshots/03-reconciliation.png) **Reconciliation asset:** 247,883 rows and every outcome counted |
| ![Checks](docs/screenshots/04-checks.png) **dbt tests as blocking Dagster checks** on fct_orders | ![Catalog](docs/screenshots/05-catalog.png) **Asset catalog:** every table described, all materialized |
| ![dbt model](docs/screenshots/06-dbt-model.png) **dbt docs:** fct_orders columns, types and tests | ![dbt DAG](docs/screenshots/07-dbt-dag.png) **dbt lineage:** sources, staging, marts, snapshot, business tests |
| ![API contracts](docs/screenshots/08-api-contracts.png) **The 4 API contracts** the loaders run against | ![Mart data](docs/screenshots/09-mart-data.png) **Mart data:** channel performance, Shopify vs GA4, 23 ms |

## Run
```bash
uv venv --python 3.12 .venv && uv pip install --python .venv -r pyproject.toml --extra test
python fake_saas/generate.py --orders 250000 --out data/universe
UNIVERSE=data/universe uvicorn fake_saas.server:app --port 8090 &
DAGSTER_HOME=$PWD/data/dagster_home dagster dev -m orchestration.definitions     # UI on :3000, Materialize all
python scripts/build_tmdl.py                                                     # regenerate the Power BI model
```
Full-scale numbers: `sh scripts/full_run.sh 250000`.

## Cost (production estimate)
| Item | Monthly |
|---|---|
| Snowflake X-Small, ~1 h/day of loads + dbt (1 credit/h, ~$3/credit) | ~$90 |
| Snowflake storage, ~20 GB | ~$1 |
| Dagster+ Serverless (starter) or a $20 VM | $10 to $20 |
| Power BI Pro, 10 users | ~$140 |
| **Total** | **~$250** |

## Docs
- ADRs: [docs/adr](docs/adr) (dlt, warehouse targets, modeling, reconciliation, Dagster, Power BI security)
- Diagrams (draw.io, 9 pages): [docs/diagrams](docs/diagrams)

## Owner todos
- Snowflake account (key-pair user), Power BI Pro / Fabric workspace, Shopify custom app token, Stripe restricted key,
  HubSpot private app token, GA4 service account. Rendering the report needs Power BI Desktop against Snowflake.
