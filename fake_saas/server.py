"""One server, four API shapes, over the generated universe. Each follows the public contract of the real API:
- Shopify Admin REST 2026-10: GET /admin/api/2026-10/{orders,customers,products}.json, X-Shopify-Access-Token,
  updated_at_min, limit<=250, cursor pages in the Link header (rel="next", page_info), leaky bucket 40 / 2 per s -> 429 + Retry-After.
- Stripe: GET /v1/{charges,refunds}, Bearer sk_..., created[gte], limit<=100, starting_after, {"data", "has_more"}.
- HubSpot CRM v3: POST /crm/v3/objects/{contacts,deals}/search (filter on lastmodifieddate >= value), GET /crm/v3/owners,
  Bearer token, limit<=200, paging.next.after.
- GA4 Data API v1beta: POST /v1beta/properties/{id}:runReport, dateRanges, dimensions, metrics, limit/offset, rowCount.
AS_OF (ISO time) hides everything that had not happened yet; each id is served at its newest version <= AS_OF."""
import base64
import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import polars as pl
from fastapi import FastAPI, Header, HTTPException, Request, Response

DATA = Path(os.getenv("UNIVERSE", "data/universe"))
TOKEN = os.getenv("FAKE_TOKEN", "local-only-token")
app = FastAPI(title="Fake SaaS APIs (Shopify, Stripe, HubSpot, GA4)")
_cache: dict[str, pl.DataFrame] = {}
_as_of = {"value": datetime.fromisoformat(os.getenv("AS_OF", "2026-11-30T23:59:59+00:00"))}
_bucket = {"level": 0.0, "t": time.monotonic()}
_lock = threading.Lock()
calls = {"shopify": 0, "stripe": 0, "hubspot": 0, "ga4": 0, "throttled": 0}


def table(name: str) -> pl.DataFrame:
    if name not in _cache:
        _cache[name] = pl.read_parquet(DATA / f"{name}.parquet")
    return _cache[name]


def latest(name: str, version_col: str, as_of: datetime) -> pl.DataFrame:
    df = table(name).filter(pl.col(version_col) <= as_of)
    return df.sort(version_col).group_by("id", maintain_order=True).last().sort([version_col, "id"])


def auth(value: str | None, scheme: str = "Bearer"):
    expected = TOKEN if scheme == "raw" else f"Bearer {TOKEN}"
    if value != expected:
        raise HTTPException(401, "invalid credentials")


def iso(v):
    return v.astimezone(timezone.utc).isoformat().replace("+00:00", "Z") if isinstance(v, datetime) else v


def rows(df: pl.DataFrame) -> list[dict]:
    return [{k: iso(v) for k, v in r.items()} for r in df.to_dicts()]


@app.post("/_control/as_of")
def set_as_of(value: str):
    _as_of["value"] = datetime.fromisoformat(value)
    return {"as_of": value}


@app.get("/_control/calls")
def get_calls():
    return calls | {"as_of": _as_of["value"].isoformat()}


# ---------- Shopify ----------
def leaky_bucket(response: Response):
    with _lock:
        now = time.monotonic()
        _bucket["level"] = max(0.0, _bucket["level"] - (now - _bucket["t"]) * 2.0) + 1   # 40 capacity, leaks 2/s
        _bucket["t"] = now
        response.headers["X-Shopify-Shop-Api-Call-Limit"] = f"{min(int(_bucket['level']), 40)}/40"
        if _bucket["level"] > 40:
            _bucket["level"] -= 1
            calls["throttled"] += 1
            raise HTTPException(429, "Exceeded 2 calls per second for api client.", headers={"Retry-After": "1.0"})


@app.get("/admin/api/2026-10/{resource}.json")
def shopify(resource: str, request: Request, response: Response, x_shopify_access_token: str | None = Header(None),
            limit: int = 50, updated_at_min: str | None = None, page_info: str | None = None):
    auth(x_shopify_access_token, "raw")
    leaky_bucket(response)
    calls["shopify"] += 1
    if resource not in ("orders", "customers", "products"):
        raise HTTPException(404)
    limit = min(limit, 250)
    if page_info:   # opaque cursor: filters travel inside it, as in Shopify
        cur = json.loads(base64.urlsafe_b64decode(page_info))
        updated_at_min, after_t, after_id = cur["min"], cur["t"], cur["id"]
    else:
        after_t, after_id = None, None
    name = f"shopify_{resource}"
    df = latest(name, "updated_at", _as_of["value"]) if resource == "orders" else table(name).filter(pl.col("updated_at") <= _as_of["value"]).sort(["updated_at", "id"])
    if updated_at_min:
        df = df.filter(pl.col("updated_at") >= datetime.fromisoformat(updated_at_min.replace("Z", "+00:00")))
    if after_t:
        t = datetime.fromisoformat(after_t)
        df = df.filter((pl.col("updated_at") > t) | ((pl.col("updated_at") == t) & (pl.col("id") > after_id)))
    page = df.head(limit)
    out = rows(page)
    if resource == "orders" and out:
        lines = table("shopify_order_lines").filter(pl.col("order_id").is_in(page["id"].implode()))
        by_order: dict[int, list] = {}
        for ln in lines.to_dicts():
            by_order.setdefault(ln["order_id"], []).append({k: v for k, v in ln.items() if k != "order_id"})
        for o in out:
            o["line_items"] = by_order.get(o["id"], [])
    if df.height > limit:
        last = page.row(-1, named=True)
        token = base64.urlsafe_b64encode(json.dumps({"min": updated_at_min, "t": last["updated_at"].isoformat(), "id": last["id"]}).encode()).decode()
        response.headers["Link"] = f'<{str(request.base_url).rstrip("/")}/admin/api/2026-10/{resource}.json?limit={limit}&page_info={token}>; rel="next"'
    return {resource: out}


# ---------- Stripe ----------
@app.get("/v1/{resource}")
def stripe(resource: str, request: Request, authorization: str | None = Header(None), limit: int = 10, starting_after: str | None = None):
    auth(authorization)
    calls["stripe"] += 1
    if resource not in ("charges", "refunds"):
        raise HTTPException(404)
    gte = request.query_params.get("created[gte]")
    df = table(f"stripe_{resource}")
    if df.height == 0:
        return {"object": "list", "data": [], "has_more": False}
    df = df.filter(pl.col("created") <= int(_as_of["value"].timestamp())).sort(["created", "id"], descending=True)   # Stripe: newest first
    if gte:
        df = df.filter(pl.col("created") >= int(gte))
    if starting_after:
        pos = df.with_row_index().filter(pl.col("id") == starting_after)["index"]
        df = df.slice(int(pos[0]) + 1) if len(pos) else df.clear()
    limit = min(limit, 100)
    data = df.head(limit).to_dicts()
    for d in data:
        if resource == "charges":
            d["metadata"] = {"shopify_order_id": d.pop("shopify_order_id")} if d.get("shopify_order_id") else {}
            d["balance_transaction"] = {"fee": d.pop("fee")}
            d["billing_details"] = {"email": d.pop("customer_email")}
    return {"object": "list", "url": f"/v1/{resource}", "data": data, "has_more": df.height > limit}


# ---------- HubSpot ----------
@app.post("/crm/v3/objects/{obj}/search")
async def hubspot_search(obj: str, request: Request, authorization: str | None = Header(None)):
    auth(authorization)
    calls["hubspot"] += 1
    body = await request.json()
    key = {"contacts": ("hubspot_contacts", "lastmodifieddate"), "deals": ("hubspot_deals", "hs_lastmodifieddate")}.get(obj)
    if not key:
        raise HTTPException(404)
    df = latest(key[0], key[1], _as_of["value"])
    for g in body.get("filterGroups", []):
        for f in g.get("filters", []):
            if f["propertyName"] == key[1] and f["operator"] == "GTE":
                df = df.filter(pl.col(key[1]) >= datetime.fromtimestamp(int(f["value"]) / 1000, timezone.utc))
    after = int(body.get("after") or 0)
    limit = min(int(body.get("limit", 100)), 200)
    if after + limit > 10_000:   # real HubSpot: search pages beyond 10,000 results return 400
        raise HTTPException(400, "Search results are limited to 10,000; narrow the filter")
    page = df.slice(after, limit)
    results = [{"id": r["id"], "properties": {k: (str(v) if v is not None else None) for k, v in r.items() if k != "id"},
                "updatedAt": r[key[1]], "archived": False} for r in rows(page)]
    out = {"total": df.height, "results": results}
    if after + limit < df.height:
        out["paging"] = {"next": {"after": str(after + limit)}}
    return out


@app.get("/crm/v3/owners")
def hubspot_owners(authorization: str | None = Header(None)):
    auth(authorization)
    calls["hubspot"] += 1
    return {"results": [{"id": r["id"], "email": r["email"], "teams": [{"name": r["team"], "primary": True}]} for r in table("hubspot_owners").to_dicts()]}


# ---------- GA4 ----------
@app.post("/v1beta/properties/{prop}:runReport")
async def ga4(prop: str, request: Request, authorization: str | None = Header(None)):
    auth(authorization)
    calls["ga4"] += 1
    body = await request.json()
    dr = body["dateRanges"][0]
    end = min(datetime.fromisoformat(dr["endDate"]).date(), _as_of["value"].date())
    df = table("ga4_daily").filter((pl.col("date") >= datetime.fromisoformat(dr["startDate"]).date()) & (pl.col("date") <= end))
    dims = [d["name"] for d in body["dimensions"]]
    mets = [m["name"] for m in body["metrics"]]
    df = df.group_by(dims).agg([pl.col(m).sum() for m in mets]).sort(dims)
    offset, limit = int(body.get("offset", 0)), min(int(body.get("limit", 10000)), 250000)
    page = df.slice(offset, limit)
    return {"dimensionHeaders": [{"name": d} for d in dims], "metricHeaders": [{"name": m, "type": "TYPE_FLOAT" if "Revenue" in m else "TYPE_INTEGER"} for m in mets],
            "rows": [{"dimensionValues": [{"value": (v.strftime("%Y%m%d") if hasattr(v, "strftime") else str(v))} for v in r[:len(dims)]],
                      "metricValues": [{"value": str(v)} for v in r[len(dims):]]} for r in page.iter_rows()],
            "rowCount": df.height, "metadata": {"currencyCode": "USD", "timeZone": "Etc/UTC"}}
