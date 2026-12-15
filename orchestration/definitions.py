"""Dagster: dlt loads -> Polars reconciliation -> dbt models, one asset graph.
Asset keys line up with dbt sources ([source, table]), so dbt models depend on the exact raw tables they read."""
import os
import shutil
import sysconfig
from pathlib import Path

import dagster as dg
from dagster_dbt import DagsterDbtTranslator, DbtCliResource, DbtProject, dbt_assets
from dagster_dlt import DagsterDltResource, DagsterDltTranslator, dlt_assets

from ingest import reconcile
from ingest.run import BASE, TOKEN, pipeline
from ingest.sources import ga4, hubspot, shopify, stripe

ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = os.environ.setdefault("WAREHOUSE", str(ROOT / "data" / "warehouse.duckdb"))   # absolute: dbt runs from transform/
# dbt from this project's environment, also when the code server runs without the venv on PATH
_dbt_name = "dbt.exe" if os.name == "nt" else "dbt"
_candidates = [Path(sysconfig.get_path("scripts")) / _dbt_name, ROOT / ".venv" / "Scripts" / _dbt_name, ROOT / ".venv" / "bin" / _dbt_name]
DBT_EXE = next((str(c) for c in _candidates if c.exists()), shutil.which("dbt") or "dbt")
os.environ["PATH"] = str(Path(DBT_EXE).parent) + os.pathsep + os.environ.get("PATH", "")   # also for prepare_if_dev's dbt parse

dbt_project = DbtProject(project_dir=ROOT / "transform", profiles_dir=ROOT / "transform")
dbt_project.prepare_if_dev()


class RawKeys(DagsterDltTranslator):
    """raw table asset key = [source, resource], e.g. ["shopify", "orders"]: the same key dbt gives source('shopify', 'orders')."""

    def get_asset_spec(self, data):
        spec = super().get_asset_spec(data)
        return spec.replace_attributes(key=dg.AssetKey([data.resource.source_name, data.resource.name]), deps=[],
                                       group_name=f"raw_{data.resource.source_name}", kinds={"dlt", "duckdb"})


def load_assets(name: str, source):
    @dlt_assets(dlt_source=source, dlt_pipeline=pipeline(name), name=f"load_{name}", dagster_dlt_translator=RawKeys())
    def _load(context: dg.AssetExecutionContext, dlt: DagsterDltResource):
        yield from dlt.run(context=context)
    return _load


loads = [load_assets("shopify", shopify(BASE, TOKEN)), load_assets("stripe", stripe(BASE, TOKEN)),
         load_assets("hubspot", hubspot(BASE, TOKEN)), load_assets("ga4", ga4(BASE, TOKEN))]


@dg.asset(key=["finance", "payment_reconciliation"], deps=[dg.AssetKey(["shopify", "orders"]), dg.AssetKey(["stripe", "charges"])],
          group_name="raw_finance", kinds={"polars", "duckdb"})
def payment_reconciliation(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    r = reconcile.run(WAREHOUSE)
    return dg.MaterializeResult(metadata={"rows": r["rows"], "seconds": r["seconds"], **{f"status_{k}": v for k, v in r["by_status"].items()}})


@dg.asset_check(asset=payment_reconciliation, blocking=True, description="At least 99% of Stripe-paid orders reconcile")
def reconciliation_match_rate() -> dg.AssetCheckResult:
    import duckdb
    con = duckdb.connect(WAREHOUSE, read_only=True)
    m, total = con.sql("select count(*) filter (where status = 'matched'), count(*) from raw_finance.payment_reconciliation "
                       "where status in ('matched', 'amount_mismatch', 'missing_charge')").fetchall()[0]
    con.close()
    rate = m / total if total else 0
    return dg.AssetCheckResult(passed=rate >= 0.99, metadata={"match_rate": round(rate, 5), "checked": total})


class Translator(DagsterDbtTranslator):
    def get_group_name(self, dbt_resource_props):
        fqn = dbt_resource_props.get("fqn", [])
        return f"dbt_{fqn[1]}" if len(fqn) > 2 else "dbt"


@dbt_assets(manifest=dbt_project.manifest_path, dagster_dbt_translator=Translator())
def dbt_models(context: dg.AssetExecutionContext, dbt: DbtCliResource):
    yield from dbt.cli(["build"], context=context).stream()


raw_keys = [k for a in loads for k in a.keys] + [payment_reconciliation.key]
freshness = dg.build_last_update_freshness_checks(assets=raw_keys, lower_bound_delta=__import__("datetime").timedelta(hours=6))

# A DuckDB file has one writer process: run in-process locally; Snowflake takes parallel steps.
everything = dg.define_asset_job("refresh_all", selection=dg.AssetSelection.all(),
                                 executor_def=dg.in_process_executor if os.getenv("DESTINATION", "duckdb") == "duckdb" else dg.multiprocess_executor)
defs = dg.Definitions(
    assets=[*loads, payment_reconciliation, dbt_models],
    asset_checks=[reconciliation_match_rate, *freshness],
    jobs=[everything],
    schedules=[dg.ScheduleDefinition(job=everything, cron_schedule="0 * * * *", name="hourly_refresh")],
    resources={"dlt": DagsterDltResource(),
               "dbt": DbtCliResource(project_dir=dbt_project, dbt_executable=DBT_EXE)},
)
