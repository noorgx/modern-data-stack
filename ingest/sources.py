"""dlt sources for Shopify, Stripe, HubSpot and GA4. Point them at the real APIs by changing base URLs and tokens
(.dlt/secrets.toml or env, e.g. SOURCES__SHOPIFY__BASE_URL / SOURCES__SHOPIFY__TOKEN); locally they hit fake_saas.
All loads are incremental and merge on the primary key, so a re-run or overlap never duplicates rows."""
from datetime import date, datetime, timedelta, timezone

import dlt
from dlt.sources.helpers import requests   # retries 429/5xx with backoff and honours Retry-After


def _next_link(resp) -> str | None:
    for part in resp.headers.get("Link", "").split(","):
        if 'rel="next"' in part:
            return part[part.index("<") + 1:part.index(">")]
    return None


@dlt.source(name="shopify")
def shopify(base_url: str = dlt.config.value, token: str = dlt.secrets.value, api_version: str = "2026-10"):
    headers = {"X-Shopify-Access-Token": token}

    def pages(resource: str, since: str):
        url, params = f"{base_url}/admin/api/{api_version}/{resource}.json", {"limit": 250, "updated_at_min": since, "status": "any"}
        while url:
            r = requests.get(url, headers=headers, params=params)
            r.raise_for_status()
            yield r.json()[resource]
            url, params = _next_link(r), None       # page_info cursor carries the filters

    @dlt.resource(primary_key="id", write_disposition="merge")
    def orders(updated_at=dlt.sources.incremental("updated_at", initial_value="2024-01-01T00:00:00Z")):
        yield from pages("orders", updated_at.last_value)

    @dlt.resource(primary_key="id", write_disposition="merge")
    def customers(updated_at=dlt.sources.incremental("updated_at", initial_value="2024-01-01T00:00:00Z")):
        yield from pages("customers", updated_at.last_value)

    @dlt.resource(primary_key="id", write_disposition="merge")
    def products(updated_at=dlt.sources.incremental("updated_at", initial_value="2024-01-01T00:00:00Z")):
        yield from pages("products", updated_at.last_value)

    return orders, customers, products


@dlt.source(name="stripe")
def stripe(base_url: str = dlt.config.value, token: str = dlt.secrets.value):
    headers = {"Authorization": f"Bearer {token}"}

    def pages(resource: str, since: int):
        params = {"limit": 100, "created[gte]": since}
        while True:
            r = requests.get(f"{base_url}/v1/{resource}", headers=headers, params=params)
            r.raise_for_status()
            body = r.json()
            if body["data"]:
                yield body["data"]
            if not body["has_more"]:
                return
            params["starting_after"] = body["data"][-1]["id"]

    @dlt.resource(primary_key="id", write_disposition="merge", columns={"metadata__shopify_order_id": {"data_type": "text"}})
    def charges(created=dlt.sources.incremental("created", initial_value=0)):
        yield from pages("charges", created.last_value)

    @dlt.resource(primary_key="id", write_disposition="merge")
    def refunds(created=dlt.sources.incremental("created", initial_value=0)):
        yield from pages("refunds", created.last_value)

    return charges, refunds


SEARCH_CAP = 10_000   # HubSpot search returns at most 10,000 results per query: restart from the last modified time


@dlt.source(name="hubspot")
def hubspot(base_url: str = dlt.config.value, token: str = dlt.secrets.value):
    headers = {"Authorization": f"Bearer {token}"}

    def search(obj: str, prop: str, since_ms: int):
        while True:
            after, last_seen, got = 0, since_ms, 0
            while True:
                body = {"filterGroups": [{"filters": [{"propertyName": prop, "operator": "GTE", "value": str(since_ms)}]}],
                        "sorts": [{"propertyName": prop, "direction": "ASCENDING"}], "limit": 200, "after": after}
                r = requests.post(f"{base_url}/crm/v3/objects/{obj}/search", headers=headers, json=body)
                r.raise_for_status()
                data = r.json()
                batch = [{"id": x["id"], **x["properties"]} for x in data["results"]]
                if batch:
                    yield batch
                    got += len(batch)
                    last_seen = int(datetime.fromisoformat(batch[-1][prop].replace("Z", "+00:00")).timestamp() * 1000)
                nxt = data.get("paging", {}).get("next", {}).get("after")
                if not nxt:
                    return
                if int(nxt) + 200 > SEARCH_CAP:
                    break
                after = int(nxt)
            since_ms = last_seen   # window restart; rows at the boundary come again and merge on id

    def ms(v: str) -> int:
        return int(datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp() * 1000)

    @dlt.resource(primary_key="id", write_disposition="merge")
    def contacts(lastmodifieddate=dlt.sources.incremental("lastmodifieddate", initial_value="2024-01-01T00:00:00Z")):
        yield from search("contacts", "lastmodifieddate", ms(lastmodifieddate.last_value))

    @dlt.resource(primary_key="id", write_disposition="merge")
    def deals(hs_lastmodifieddate=dlt.sources.incremental("hs_lastmodifieddate", initial_value="2024-01-01T00:00:00Z")):
        yield from search("deals", "hs_lastmodifieddate", ms(hs_lastmodifieddate.last_value))

    @dlt.resource(primary_key="id", write_disposition="replace")
    def owners():
        r = requests.get(f"{base_url}/crm/v3/owners", headers=headers)
        r.raise_for_status()
        yield [{"id": o["id"], "email": o["email"], "team": next((t["name"] for t in o["teams"] if t.get("primary")), None)} for o in r.json()["results"]]

    return contacts, deals, owners


GA4_DIMS = ["date", "sessionSource", "sessionMedium", "sessionCampaignName", "country"]
GA4_METRICS = ["sessions", "totalUsers", "purchases", "purchaseRevenue"]


@dlt.source(name="ga4")
def ga4(base_url: str = dlt.config.value, token: str = dlt.secrets.value, property_id: str = "123456789", lookback_days: int = 3):
    headers = {"Authorization": f"Bearer {token}"}

    @dlt.resource(primary_key=["date", "sessionSource", "sessionMedium", "sessionCampaignName", "country"], write_disposition="merge")
    def daily(day=dlt.sources.incremental("date", initial_value="2024-01-01")):
        # GA4 numbers settle for ~72 h: re-read the last few days every run and merge
        start = (date.fromisoformat(day.last_value) - timedelta(days=lookback_days)).isoformat() if day.last_value > "2024-01-01" else day.last_value
        offset = 0
        while True:
            body = {"dateRanges": [{"startDate": start, "endDate": datetime.now(timezone.utc).date().isoformat()}],
                    "dimensions": [{"name": d} for d in GA4_DIMS], "metrics": [{"name": m} for m in GA4_METRICS], "limit": 10000, "offset": offset}
            r = requests.post(f"{base_url}/v1beta/properties/{property_id}:runReport", headers=headers, json=body)
            r.raise_for_status()
            rep = r.json()
            out = []
            for row in rep.get("rows", []):
                d = {k: v["value"] for k, v in zip(GA4_DIMS, row["dimensionValues"])}
                d["date"] = f"{d['date'][:4]}-{d['date'][4:6]}-{d['date'][6:]}"
                for k, v in zip(GA4_METRICS, row["metricValues"]):
                    d[k] = float(v["value"]) if k == "purchaseRevenue" else int(v["value"])
                out.append(d)
            if out:
                yield out
            offset += 10000
            if offset >= rep.get("rowCount", 0):
                return

    return daily
