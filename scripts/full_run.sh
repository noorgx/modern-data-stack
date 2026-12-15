#!/usr/bin/env sh
# Full-scale numbers: generate N orders, first load, a week later incremental load, reconciliation, dbt build.
set -e
N=${1:-250000}
PY=${PY:-.venv/Scripts/python}
DBT=${DBT:-.venv/Scripts/dbt}
rm -rf data/universe data/warehouse.duckdb "$HOME/.dlt/pipelines/shopify" "$HOME/.dlt/pipelines/stripe" "$HOME/.dlt/pipelines/hubspot" "$HOME/.dlt/pipelines/ga4" "$HOME/.dlt/pipelines/reconciliation"
$PY fake_saas/generate.py --orders "$N" --out data/universe
UNIVERSE=data/universe AS_OF=2026-11-30T23:59:59+00:00 $PY -m uvicorn fake_saas.server:app --port 8091 --log-level warning &
SERVER=$!
trap 'kill $SERVER 2>/dev/null' EXIT
curl -s --retry 30 --retry-all-errors --retry-delay 1 -o /dev/null localhost:8091/_control/calls
echo "== first load (as of 2026-11-30)"; SAAS_BASE_URL=http://127.0.0.1:8091 $PY -m ingest.run
curl -s localhost:8091/_control/calls; echo
curl -s -X POST "localhost:8091/_control/as_of?value=2026-12-07T23:59:59%2B00:00" >/dev/null
echo "== incremental load (as of 2026-12-07)"; SAAS_BASE_URL=http://127.0.0.1:8091 $PY -m ingest.run
echo "== reconciliation"; $PY -m ingest.reconcile
echo "== dbt build"; start=$(date +%s); PYTHONIOENCODING=utf-8 DBT_PROFILES_DIR=transform $DBT build --project-dir transform --full-refresh -q; echo "dbt build seconds: $(( $(date +%s) - start ))"
