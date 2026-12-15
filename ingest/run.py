"""Run all four loads. DESTINATION=duckdb (default, data/warehouse.duckdb) or snowflake (credentials in .dlt/secrets.toml)."""
import json
import os
import time

import dlt

from ingest.sources import ga4, hubspot, shopify, stripe

BASE = os.getenv("SAAS_BASE_URL", "http://127.0.0.1:8090")
TOKEN = os.getenv("SAAS_TOKEN", "local-only-token")


def pipeline(name: str):
    dest = os.getenv("DESTINATION", "duckdb")
    target = dlt.destinations.duckdb(os.getenv("WAREHOUSE", "data/warehouse.duckdb")) if dest == "duckdb" else dest
    return dlt.pipeline(pipeline_name=name, destination=target, dataset_name=f"raw_{name}", progress="log" if os.getenv("DLT_PROGRESS") else None)


def run_all() -> dict:
    report = {}
    for name, src in [("shopify", shopify(BASE, TOKEN)), ("stripe", stripe(BASE, TOKEN)), ("hubspot", hubspot(BASE, TOKEN)), ("ga4", ga4(BASE, TOKEN))]:
        t = time.perf_counter()
        p = pipeline(name)
        info = p.run(src)
        rows = {k: v for k, v in p.last_trace.last_normalize_info.row_counts.items() if not k.startswith("_dlt")}
        report[name] = {"seconds": round(time.perf_counter() - t, 1), "rows": rows, "failed_jobs": info.has_failed_jobs}
    return report


if __name__ == "__main__":
    print(json.dumps(run_all(), indent=1))
