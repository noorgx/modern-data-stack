"""Applies the Power BI role's rules (same Security seed) to the dbt marts and checks what each person can see.
Runs on the built warehouse (after `dbt build`)."""
import os
from pathlib import Path

import duckdb
import pytest

WH = os.getenv("WAREHOUSE", str(Path(__file__).resolve().parent.parent / "data" / "warehouse.duckdb"))
pytestmark = pytest.mark.skipif(not Path(WH).exists(), reason="build the warehouse first")


def visible(user: str) -> dict:
    con = duckdb.connect(WH, read_only=True)
    team, region = con.execute("select team, region from security.dim_security where user_email = ?", [user]).fetchall()[0]
    def reg_on(alias=""):
        return "true" if region == "ALL" else f"{alias}region = '{region}'"
    reg = reg_on()
    q = {
        "orders": f"select count(*) from core.fct_orders o join core.dim_customer c on c.customer_key = o.customer_key where {reg_on('c.')}",   # Customer filter flows to Orders
        "deals": f"select count(*) from sales.fct_deals where {reg}" if team in ("Leadership", "Sales", "Regional") else None,
        "sessions": f"select coalesce(sum(sessions), 0) from marketing.fct_web_sessions_daily where {reg}" if team in ("Leadership", "Marketing", "Regional") else None,
        "payments": "select count(*) from finance.fct_payments" if team in ("Leadership", "Finance") else None,
    }
    out = {k: (con.execute(v).fetchall()[0][0] if v else 0) for k, v in q.items()}
    out["regions"] = {r[0] for r in con.execute(f"select distinct c.region from core.fct_orders o join core.dim_customer c using (customer_key) where {reg_on('c.')}").fetchall()}
    con.close()
    return out


def test_leadership_sees_everything():
    ceo = visible("ceo@example.com")
    assert ceo["regions"] == {"NA", "EU", "UK", "APAC"} and ceo["deals"] > 0 and ceo["sessions"] > 0 and ceo["payments"] > 0


def test_regional_manager_sees_only_their_region_and_no_payments():
    eu, ceo = visible("eu.manager@example.com"), visible("ceo@example.com")
    assert eu["regions"] == {"EU"} and 0 < eu["orders"] < ceo["orders"] and eu["payments"] == 0 and 0 < eu["deals"] < ceo["deals"]


def test_sales_rep_sees_region_deals_but_not_marketing_or_finance():
    rep = visible("rep5@example.com")
    assert rep["regions"] == {"EU"} and rep["deals"] > 0 and rep["sessions"] == 0 and rep["payments"] == 0


def test_marketing_sees_all_traffic_but_no_deals_or_payments():
    m = visible("head.marketing@example.com")
    assert m["sessions"] == visible("ceo@example.com")["sessions"] and m["deals"] == 0 and m["payments"] == 0


def test_finance_sees_payments_not_deals():
    f = visible("cfo@example.com")
    assert f["payments"] > 0 and f["deals"] == 0


def test_regions_add_up_to_the_whole():
    total = visible("ceo@example.com")["orders"]
    parts = sum(visible(u)["orders"] for u in ["rep0@example.com", "rep5@example.com", "rep8@example.com", "rep10@example.com"])
    con = duckdb.connect(WH, read_only=True)
    unknown = con.execute("select count(*) from core.fct_orders o join core.dim_customer c using (customer_key) where c.region = 'Unknown'").fetchall()[0][0]
    con.close()
    assert parts + unknown == total
