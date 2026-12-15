import re
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from fake_saas.generate import build  # noqa: E402
from ingest.reconcile import reconcile  # noqa: E402
from ingest.sources import _next_link  # noqa: E402
from scripts import build_tmdl  # noqa: E402


def test_reconciliation_statuses():
    orders = pl.DataFrame({"id": [1, 2, 3, 4], "name": ["#1", "#2", "#3", "#4"], "currency": ["USD", "EUR", "USD", "USD"],
                           "total_price": [10.0, 20.0, 30.0, 40.0], "gateway": ["stripe", "stripe", "stripe", "paypal"],
                           "financial_status": ["paid"] * 4, "created_at": [None] * 4})
    charges = pl.DataFrame({"charge_id": ["ch_a", "ch_b", "ch_z"], "amount": [1000, 1500, 999], "charge_currency": ["usd", "eur", "usd"],
                            "fee": [59, 74, 59], "order_ref": ["1", "2", None], "created": [1, 2, 3]})
    out = dict(reconcile(orders, charges).select("recon_key", "status").iter_rows())
    assert out == {"1": "matched", "2": "amount_mismatch", "3": "missing_charge", "4": "other_gateway", "ch_z": "orphan_charge"}


def test_generator_links_sources():
    t = build(3000, seed=1)
    orders = t["shopify_orders"].sort("updated_at").group_by("id").last()
    stripe_paid = orders.filter(pl.col("gateway") == "stripe")
    linked = t["stripe_charges"].filter(pl.col("shopify_order_id").is_not_null())
    assert 0.99 < linked.height / stripe_paid.height <= 1.0                     # ~0.1% charges missing on purpose
    assert t["hubspot_contacts"]["email"].is_in(t["shopify_customers"]["email"].implode()).any()
    ga_rev, shop = t["ga4_daily"]["purchaseRevenue"].sum(), orders.height
    assert ga_rev > 0 and t["ga4_daily"]["purchases"].sum() == t["shopify_orders"].filter(pl.col("updated_at") == pl.col("created_at")).height


def test_shopify_link_header_parsing():
    class R:
        headers = {"Link": '<https://x/admin/api/2026-10/orders.json?limit=250&page_info=abc>; rel="next"'}
    assert _next_link(R()).endswith("page_info=abc")
    R.headers = {"Link": '<https://x/p?page_info=a>; rel="previous", <https://x/p?page_info=b>; rel="next"'}
    assert _next_link(R()).endswith("page_info=b")
    R.headers = {}
    assert _next_link(R()) is None


def test_every_dax_column_reference_exists():
    cols = {(t, c[0]) for t, (_, _, cl) in build_tmdl.T.items() for c in cl}
    exprs = [m[1] for ms in build_tmdl.M.values() for m in ms] + list(build_tmdl.ROLE.values())
    refs = set()
    for e in exprs:
        for t, c in re.findall(r"(?:'([^']+)'|\b([A-Z][A-Za-z]+))\[([^\]]+)\]", e) and [(a or b, c) for a, b, c in re.findall(r"(?:'([^']+)'|\b([A-Z][A-Za-z]+))\[([^\]]+)\]", e)]:
            refs.add((t, c))
    missing = refs - cols
    assert refs and not missing, missing


def test_role_covers_every_table_with_restricted_data():
    assert set(build_tmdl.ROLE) == {"Order Lines", "Customer", "Web Sessions", "Deals", "Payments"}
