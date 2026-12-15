"""Seeded business universe for 4 SaaS sources (synthetic, labeled as such).
Links between sources are what a real stack has to reconcile:
- Shopify orders carry landing_site with utm_source/utm_medium/utm_campaign (GA4 uses the same campaigns).
- Stripe charges carry metadata.shopify_order_id; ~0.4% charges have no order, ~0.3% orders are paid by PayPal (no charge),
  ~0.1% are captured for a different amount and ~0.1% of Stripe orders have no charge.
- HubSpot contacts share emails with Shopify customers; deals belong to owners in regional sales teams.
- Records change over time (refunds, fulfilment, deal stages, lifecycle stages): every version has its updated_at,
  and the API serves the newest version at or before AS_OF, so a later AS_OF is a real incremental delta.
Usage: python fake_saas/generate.py --orders 250000 --out data/universe"""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import polars as pl

START = datetime(2025, 1, 1, tzinfo=timezone.utc)
END = datetime(2026, 12, 14, tzinfo=timezone.utc)
REGIONS = {"NA": ("USD", ["US", "CA"]), "EU": ("EUR", ["DE", "FR", "NL", "ES"]), "UK": ("GBP", ["GB"]), "APAC": ("USD", ["AU", "SG", "JP"])}
CHANNELS = [  # source, medium, campaign, share of sessions, conversion rate
    ("google", "cpc", "brand_search", 0.20, 0.045), ("google", "cpc", "generic_search", 0.16, 0.022), ("google", "organic", "(organic)", 0.22, 0.028),
    ("facebook", "paid_social", "prospecting_q", 0.12, 0.012), ("instagram", "paid_social", "retargeting", 0.06, 0.038), ("newsletter", "email", "weekly_digest", 0.08, 0.051),
    ("(direct)", "(none)", "(direct)", 0.12, 0.033), ("partner_blog", "referral", "affiliate_2026", 0.04, 0.026)]
CATEGORIES = ["Bags", "Bottles", "Apparel", "Desk", "Outdoor", "Kitchen"]


def ts(rng, n, lo=START, hi=END):
    span = (hi - lo).total_seconds()
    # growth: more activity later (a growing business), plus weekly seasonality via rejection is overkill; use a power curve
    u = rng.random(n) ** 0.75
    return [lo + timedelta(seconds=float(s)) for s in u * span]


def build(orders: int, seed: int = 7) -> dict[str, pl.DataFrame]:
    rng = np.random.default_rng(seed)
    n_cust = max(orders // 4, 1000)
    region = rng.choice(list(REGIONS), n_cust, p=[0.45, 0.25, 0.18, 0.12])
    country = [rng.choice(REGIONS[r][1]) for r in region]
    cust_created = ts(rng, n_cust, START - timedelta(days=200), END - timedelta(days=5))
    customers = pl.DataFrame({
        "id": np.arange(7_000_000_000, 7_000_000_000 + n_cust), "email": [f"customer{i}@example.com" for i in range(n_cust)],
        "first_name": rng.choice(["Ava", "Liam", "Mia", "Noah", "Zoe", "Omar", "Lena", "Kai", "Sara", "Yuki"], n_cust),
        "last_name": rng.choice(["Smith", "Garcia", "Muller", "Martin", "Rossi", "Khan", "Tanaka", "Brown"], n_cust),
        "country_code": country, "region": region, "created_at": cust_created, "updated_at": cust_created,
        "accepts_marketing": rng.random(n_cust) < 0.55})

    n_prod = 300
    cat = rng.choice(CATEGORIES, n_prod)
    products = pl.DataFrame({"id": np.arange(8_100_000_000, 8_100_000_000 + n_prod), "title": [f"{c} item {i}" for i, c in enumerate(cat)],
                             "product_type": cat, "price": np.round(rng.lognormal(3.3, 0.55, n_prod), 2),
                             "created_at": [START - timedelta(days=300)] * n_prod, "updated_at": [START - timedelta(days=300)] * n_prod})

    # orders: customer, channel, time
    ch_idx = rng.choice(len(CHANNELS), orders, p=np.array([c[3] * c[4] for c in CHANNELS]) / sum(c[3] * c[4] for c in CHANNELS))
    cust_idx = rng.integers(0, n_cust, orders)
    created = ts(rng, orders)
    created = [max(c, cust_created[k] + timedelta(minutes=5)) for c, k in zip(created, cust_idx)]
    n_lines = rng.choice([1, 2, 3, 4], orders, p=[0.55, 0.28, 0.12, 0.05])
    line_order = np.repeat(np.arange(orders), n_lines)
    line_prod = rng.integers(0, n_prod, len(line_order))
    qty = rng.choice([1, 1, 1, 2, 3], len(line_order))
    fx = {"USD": 1.0, "EUR": 0.92, "GBP": 0.79}
    cur = np.array([REGIONS[region[k]][0] for k in cust_idx])
    price_local = np.round(products["price"].to_numpy()[line_prod] * np.array([fx[c] for c in cur[line_order]]), 2)
    lines = pl.DataFrame({"order_idx": line_order, "id": np.arange(9_000_000_000, 9_000_000_000 + len(line_order)),
                          "product_id": products["id"].to_numpy()[line_prod], "quantity": qty, "price": price_local})
    subtotal = lines.group_by("order_idx").agg((pl.col("price") * pl.col("quantity")).sum().alias("subtotal")).sort("order_idx")["subtotal"].to_numpy()
    discount = np.where(rng.random(orders) < 0.18, np.round(subtotal * 0.1, 2), 0.0)
    shipping = np.where(subtotal - discount >= 75, 0.0, 6.95)
    tax = np.round((subtotal - discount) * np.where(cur == "USD", 0.07, 0.2), 2)
    total = np.round(subtotal - discount + shipping + tax, 2)
    gateway = np.where(rng.random(orders) < 0.003, "paypal", "stripe")
    src = [CHANNELS[i] for i in ch_idx]
    order_ids = np.arange(5_000_000_000, 5_000_000_000 + orders)
    base = pl.DataFrame({
        "id": order_ids, "name": [f"#{1001 + i}" for i in range(orders)], "customer_id": customers["id"].to_numpy()[cust_idx],
        "email": customers["email"].to_numpy()[cust_idx], "created_at": created, "currency": cur, "subtotal_price": np.round(subtotal - discount, 2),
        "total_discounts": discount, "total_shipping": shipping, "total_tax": tax, "total_price": total, "gateway": gateway,
        "landing_site": [f"/?utm_source={s}&utm_medium={m}&utm_campaign={c}" if s != "(direct)" else "/" for s, m, c, *_ in src],
        "source_name": "web", "financial_status": "paid", "fulfillment_status": None, "cancelled_at": None, "refunded_amount": 0.0})
    base = base.with_columns(pl.col("created_at").alias("updated_at"), pl.col("created_at").alias("processed_at"),
                             pl.col("fulfillment_status").cast(pl.Utf8), pl.col("cancelled_at").cast(pl.Datetime("us", "UTC")))
    # versions: fulfilment 1-4 days later; 3% refunded 5-30 days later
    fulfil_at = [c + timedelta(hours=float(h)) for c, h in zip(created, rng.uniform(20, 96, orders))]
    v_fulfil = base.with_columns(pl.Series("updated_at", fulfil_at), pl.lit("fulfilled").alias("fulfillment_status"))
    refund_mask = rng.random(orders) < 0.03
    refund_at = [c + timedelta(days=float(d)) for c, d in zip(created, rng.uniform(5, 30, orders))]
    v_refund = base.with_columns(pl.Series("updated_at", refund_at), pl.lit("fulfilled").alias("fulfillment_status"),
                                 pl.lit("refunded").alias("financial_status"), pl.col("total_price").alias("refunded_amount")).filter(pl.Series(refund_mask))
    order_versions = pl.concat([base, v_fulfil, v_refund]).filter(pl.col("updated_at") <= END)
    lines = lines.with_columns(pl.Series("order_id", order_ids[lines["order_idx"].to_numpy()])).drop("order_idx")

    # Stripe: a charge per stripe-paid order, fee 2.9% + 0.30, refund object for refunds; plus orphan charges
    paid = base.filter(pl.col("gateway") == "stripe")
    cents = (paid["total_price"] * 100).round().cast(pl.Int64)
    charges = pl.DataFrame({
        "id": [f"ch_{i:014d}" for i in range(paid.height)], "object": "charge", "amount": cents, "currency": paid["currency"].str.to_lowercase(),
        "created": paid["created_at"].map_elements(lambda d: int(d.timestamp()) + 3, return_dtype=pl.Int64), "status": "succeeded",
        "customer_email": paid["email"], "shopify_order_id": paid["id"].cast(pl.Utf8), "fee": (cents * 0.029 + 30).round().cast(pl.Int64)})
    # real-world noise: 0.1% captured for a different amount (manual adjustment), 0.1% charge never recorded
    adjust = rng.random(charges.height) < 0.001
    charges = charges.with_columns(pl.when(pl.Series(adjust)).then(pl.col("amount") - 500).otherwise(pl.col("amount")).alias("amount"))
    charges = charges.filter(pl.Series(rng.random(charges.height) >= 0.001))
    n_orphan = max(int(paid.height * 0.004), 1)
    orphan_t = ts(rng, n_orphan)
    orphans = pl.DataFrame({"id": [f"ch_x{i:013d}" for i in range(n_orphan)], "object": "charge", "amount": rng.integers(1500, 30000, n_orphan),
                            "currency": "usd", "created": [int(t.timestamp()) for t in orphan_t], "status": "succeeded",
                            "customer_email": [f"unknown{i}@example.net" for i in range(n_orphan)], "shopify_order_id": pl.Series([None] * n_orphan, dtype=pl.Utf8),
                            "fee": rng.integers(60, 900, n_orphan)})
    charges = pl.concat([charges, orphans.with_columns(pl.col("amount").cast(pl.Int64), pl.col("fee").cast(pl.Int64))])
    ref = v_refund.filter(pl.col("gateway") == "stripe").join(charges.select("id", "shopify_order_id", "amount", "currency"),
                                                             left_on=pl.col("id").cast(pl.Utf8), right_on="shopify_order_id")
    refunds = pl.DataFrame({"id": [f"re_{i:014d}" for i in range(ref.height)], "object": "refund", "charge": ref["id_right"], "amount": ref["amount"],
                            "currency": ref["currency"], "created": ref["updated_at"].map_elements(lambda d: int(d.timestamp()), return_dtype=pl.Int64),
                            "status": "succeeded"}) if ref.height else pl.DataFrame()

    # HubSpot: contacts for 45% of customers + B2B leads; lifecycle stage changes are versions
    hs_mask = rng.random(n_cust) < 0.45
    hc = customers.filter(pl.Series(hs_mask))
    n_leads = n_cust // 10
    leads_t = ts(rng, n_leads)
    contacts = pl.concat([
        pl.DataFrame({"id": [str(100000 + i) for i in range(hc.height)], "email": hc["email"], "firstname": hc["first_name"], "lastname": hc["last_name"],
                      "country": hc["country_code"], "lifecyclestage": "customer", "hs_analytics_source": rng.choice(["PAID_SEARCH", "ORGANIC_SEARCH", "SOCIAL_MEDIA", "EMAIL_MARKETING", "DIRECT_TRAFFIC"], hc.height),
                      "createdate": hc["created_at"], "lastmodifieddate": hc["created_at"]}),
        pl.DataFrame({"id": [str(900000 + i) for i in range(n_leads)], "email": [f"buyer{i}@retailer{i % 900}.example" for i in range(n_leads)],
                      "firstname": rng.choice(["Ana", "Ben", "Chen", "Dina"], n_leads), "lastname": rng.choice(["Lopez", "Ng", "Okafor", "Weber"], n_leads),
                      "country": rng.choice(sum((v[1] for v in REGIONS.values()), []), n_leads), "lifecyclestage": "lead",
                      "hs_analytics_source": rng.choice(["REFERRALS", "OFFLINE", "PAID_SEARCH"], n_leads), "createdate": leads_t, "lastmodifieddate": leads_t})])
    upgrade = contacts.filter(pl.col("lifecyclestage") == "lead").sample(fraction=0.35, seed=seed)
    up_t = [c + timedelta(days=float(d)) for c, d in zip(upgrade["createdate"], rng.uniform(3, 60, upgrade.height))]
    contact_versions = pl.concat([contacts, upgrade.with_columns(pl.lit("salesqualifiedlead").alias("lifecyclestage"), pl.Series("lastmodifieddate", up_t))]
                                 ).filter(pl.col("lastmodifieddate") <= END)
    owners = pl.DataFrame({"id": [str(500 + i) for i in range(12)], "email": [f"rep{i}@example.com" for i in range(12)],
                           "team": ["Sales NA"] * 5 + ["Sales EU"] * 3 + ["Sales UK"] * 2 + ["Sales APAC"] * 2})
    n_deals = max(n_leads // 3, 50)
    deal_t = ts(rng, n_deals)
    stages = ["appointmentscheduled", "qualifiedtobuy", "presentationscheduled", "decisionmakerboughtin", "contractsent", "closedwon", "closedlost"]
    deals0 = pl.DataFrame({"id": [str(3_000_000 + i) for i in range(n_deals)], "dealname": [f"Wholesale order {i}" for i in range(n_deals)],
                           "amount": np.round(rng.lognormal(8.3, 0.7, n_deals), 0), "pipeline": "default", "dealstage": "appointmentscheduled",
                           "hubspot_owner_id": rng.choice(owners["id"].to_list(), n_deals), "contact_id": rng.choice(contacts.filter(pl.col("lifecyclestage") == "lead")["id"].to_list(), n_deals),
                           "createdate": deal_t, "closedate": pl.Series([None] * n_deals, dtype=pl.Datetime("us", "UTC")), "hs_lastmodifieddate": deal_t})
    versions = [deals0]
    cur_t = list(deal_t)
    alive = np.ones(n_deals, bool)
    for step, stage in enumerate(stages[1:5], 1):
        cur_t = [t + timedelta(days=float(d)) for t, d in zip(cur_t, rng.uniform(2, 20, n_deals))]
        alive &= rng.random(n_deals) < 0.8
        versions.append(deals0.with_columns(pl.lit(stage).alias("dealstage"), pl.Series("hs_lastmodifieddate", cur_t)).filter(pl.Series(alive)))
    end_t = [t + timedelta(days=float(d)) for t, d in zip(cur_t, rng.uniform(3, 25, n_deals))]
    won = rng.random(n_deals) < 0.55
    final = deals0.with_columns(pl.Series("dealstage", np.where(won, "closedwon", "closedlost")), pl.Series("hs_lastmodifieddate", end_t),
                                pl.Series("closedate", end_t)).filter(pl.Series(alive))
    deal_versions = pl.concat(versions + [final]).filter(pl.col("hs_lastmodifieddate") <= END)

    # GA4 daily report rows: date x channel x country; purchases = Shopify orders from that channel that day
    o = base.with_columns(pl.col("created_at").dt.date().alias("date"), pl.Series("channel", ch_idx), pl.Series("country", np.array(country)[cust_idx]))
    o = o.with_columns((pl.col("total_price") / pl.col("currency").replace_strict(fx, return_dtype=pl.Float64)).alias("total_usd"))   # GA4 reports in the property currency
    purch = o.group_by("date", "channel", "country").agg(pl.len().alias("purchases"), pl.col("total_usd").sum().alias("rev_local"))
    ga = purch.with_columns(
        (pl.col("purchases") / pl.col("channel").map_elements(lambda i: CHANNELS[i][4], return_dtype=pl.Float64) * pl.lit(1.0)).round().cast(pl.Int64).alias("sessions"))
    ga = ga.with_columns((pl.col("sessions") * 0.82).round().cast(pl.Int64).alias("totalUsers"),
                         pl.col("channel").map_elements(lambda i: CHANNELS[i][0], return_dtype=pl.Utf8).alias("sessionSource"),
                         pl.col("channel").map_elements(lambda i: CHANNELS[i][1], return_dtype=pl.Utf8).alias("sessionMedium"),
                         pl.col("channel").map_elements(lambda i: CHANNELS[i][2], return_dtype=pl.Utf8).alias("sessionCampaignName"),
                         pl.col("rev_local").round(2).alias("purchaseRevenue")).drop("channel", "rev_local")
    return {"shopify_customers": customers.drop("region"), "shopify_products": products, "shopify_orders": order_versions, "shopify_order_lines": lines,
            "stripe_charges": charges, "stripe_refunds": refunds, "hubspot_contacts": contact_versions, "hubspot_owners": owners,
            "hubspot_deals": deal_versions, "ga4_daily": ga.sort("date")}


if __name__ == "__main__":
    import time
    ap = argparse.ArgumentParser()
    ap.add_argument("--orders", type=int, default=250_000)
    ap.add_argument("--out", default="data/universe")
    a = ap.parse_args()
    t = time.time()
    tables = build(a.orders)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.write_parquet(out / f"{name}.parquet")
        print(f"{name:22} {df.height:>10,}")
    print(f"generated in {time.time() - t:.1f}s")
