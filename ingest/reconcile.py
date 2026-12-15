"""Payment reconciliation in Polars: every Shopify order paid through Stripe should have exactly one Stripe charge of the
same amount and currency. Output (one row per order or orphan charge) is loaded with dlt, so it lands in DuckDB or
Snowflake the same way as the raw sources.
status: matched | amount_mismatch | missing_charge | orphan_charge | other_gateway"""
import os
import time

import dlt
import duckdb
import polars as pl


def read(warehouse: str) -> tuple[pl.DataFrame, pl.DataFrame]:
    con = duckdb.connect(warehouse, read_only=True)
    orders = con.sql("select id, name, currency, total_price, gateway, financial_status, created_at from raw_shopify.orders").pl()
    charges = con.sql("select id as charge_id, amount, currency as charge_currency, balance_transaction__fee as fee, "
                      "metadata__shopify_order_id as order_ref, created from raw_stripe.charges").pl()
    con.close()
    return orders, charges


def reconcile(orders: pl.DataFrame, charges: pl.DataFrame) -> pl.DataFrame:
    o = orders.with_columns(pl.col("id").cast(pl.Utf8).alias("order_ref"), (pl.col("total_price") * 100).round().cast(pl.Int64).alias("order_cents"))
    joined = o.join(charges, on="order_ref", how="full", coalesce=True)
    status = (pl.when(pl.col("id").is_null()).then(pl.lit("orphan_charge"))
              .when(pl.col("gateway") != "stripe").then(pl.lit("other_gateway"))
              .when(pl.col("charge_id").is_null()).then(pl.lit("missing_charge"))
              .when((pl.col("amount") != pl.col("order_cents")) | (pl.col("charge_currency") != pl.col("currency").str.to_lowercase())).then(pl.lit("amount_mismatch"))
              .otherwise(pl.lit("matched")))
    return joined.select(
        pl.coalesce(pl.col("order_ref"), pl.col("charge_id")).alias("recon_key"), pl.col("id").alias("order_id"), "name", "charge_id",
        pl.col("currency").alias("order_currency"), pl.col("order_cents"), pl.col("amount").alias("charge_cents"), pl.col("fee").alias("fee_cents"),
        (pl.col("amount").fill_null(0) - pl.col("order_cents").fill_null(0)).alias("difference_cents"), status.alias("status"))


def run(warehouse: str = "data/warehouse.duckdb") -> dict:
    t = time.perf_counter()
    df = reconcile(*read(warehouse))
    dest = os.getenv("DESTINATION", "duckdb")
    target = dlt.destinations.duckdb(warehouse) if dest == "duckdb" else dest
    p = dlt.pipeline(pipeline_name="reconciliation", destination=target, dataset_name="raw_finance")
    p.run(df.to_arrow(), table_name="payment_reconciliation", write_disposition="replace")
    counts = dict(df.group_by("status").len().sort("status").iter_rows())
    return {"rows": df.height, "by_status": counts, "seconds": round(time.perf_counter() - t, 2)}


if __name__ == "__main__":
    import json
    print(json.dumps(run(os.getenv("WAREHOUSE", "data/warehouse.duckdb")), indent=1))
