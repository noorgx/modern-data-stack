"""Writes docs/diagrams/architecture.drawio (9 pages). Run: python scripts/generate_diagrams.py
Export: draw.io -x -f png -p <page, from 1> -o docs/diagrams/<n>.png docs/diagrams/architecture.drawio
"""

import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "architecture.drawio"

# One color meaning on every page
OURS = "#1971C2"  # built in this repo
EXT = "#E8590C"  # outside systems and people's tools
DATA = "#2B8A3E"  # data stores, queues, caches
INFRA = "#495057"  # hosting, CI, network
RED = "#C92A2A"  # failure path
GREY = "#868E96"
FILL = {OURS: "#E7F5FF", EXT: "#FFF4E6", DATA: "#EBFBEE", INFRA: "#F1F3F5", RED: "#FFF5F5"}

# AWS architecture icon colors (official categories)
AWS_COMPUTE = "#ED7100"
AWS_DB = "#C925D1"
AWS_STORAGE = "#7AA116"
AWS_NET = "#8C4FFF"
AWS_SEC = "#DD344C"
AWS_MGMT = "#E7157B"
AWS_APP = "#E7157B"


class Page:
    def __init__(self, key, name, w=1500, h=900):
        self.key, self.name, self.w, self.h = key, name, w, h
        self.cells, self.n = [], 1

    def id(self):
        self.n += 1
        return f"{self.key}{self.n}"

    def add(self, style, value="", x=0, y=0, w=120, h=60, parent="1", edge=False, src=None, tgt=None, points=None):
        cid = self.id()
        a = f'id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" style="{style}" parent="{parent}"'
        if edge:
            a += ' edge="1"' + (f' source="{src}"' if src else "") + (f' target="{tgt}"' if tgt else "")
            pts = ""
            if points:
                pts = '<Array as="points">' + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in points) + "</Array>"
            geo = f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry>'
        else:
            a += ' vertex="1"'
            geo = f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
        self.cells.append(f"<mxCell {a}>{geo}</mxCell>")
        return cid

    def title(self, text, sub=""):
        self.add("text;html=1;fontSize=20;fontStyle=1;align=left;verticalAlign=middle;", text, 40, 16, 1000, 32)
        if sub:
            self.add("text;html=1;fontSize=12;fontColor=#495057;align=left;verticalAlign=middle;", sub, 40, 46, 1300, 22)

    def box(self, label, x, y, w, h, color, bold=False, size=12):
        return self.add(
            f"rounded=1;arcSize=8;html=1;whiteSpace=wrap;fillColor={FILL.get(color, '#FFFFFF')};strokeColor={color};"
            f"strokeWidth=1.5;fontSize={size};{'fontStyle=1;' if bold else ''}",
            label, x, y, w, h,
        )

    def db(self, label, x, y, w=120, h=74, color=DATA):
        return self.add(
            f"shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;html=1;whiteSpace=wrap;fillColor={FILL[color]};"
            f"strokeColor={color};strokeWidth=1.5;fontSize=11;",
            label, x, y, w, h,
        )

    def queue(self, label, x, y, w=150, h=48):
        return self.add(
            f"shape=mxgraph.basic.layered_rect;dx=8;html=1;whiteSpace=wrap;fillColor={FILL[DATA]};strokeColor={DATA};"
            "strokeWidth=1.5;fontSize=11;",
            label, x, y, w, h,
        )

    def redis(self, label, x, y, size=54):
        # Official Redis logo shape from the draw.io "mscae" / "cisco" set is not stable; use the AWS ElastiCache icon.
        return self.aws("elasticache_for_redis", label, x, y, AWS_DB, size)

    def group(self, label, x, y, w, h, color, dashed=True):
        return self.add(
            f"rounded=1;arcSize=3;html=1;fillColor=none;{'dashed=1;' if dashed else ''}strokeColor={color};strokeWidth=2;"
            f"verticalAlign=top;align=left;spacingLeft=10;spacingTop=4;fontStyle=1;fontColor={color};fontSize=12;",
            label, x, y, w, h,
        )

    def aws_group(self, kind, label, x, y, w, h, stroke, dashed=False):
        icons = {"cloud": "group_aws_cloud_alt", "region": "group_region", "vpc": "group_vpc2",
                 "public": "group_security_group", "private": "group_security_group", "az": None}
        icon = icons.get(kind)
        style = (
            f"points=[];outlineConnect=0;html=1;whiteSpace=wrap;fontSize=12;fontStyle=1;container=1;collapsible=0;"
            f"recursiveResize=0;shape=mxgraph.aws4.group;grIcon=mxgraph.aws4.{icon};strokeColor={stroke};fillColor=none;"
            f"verticalAlign=top;align=left;spacingLeft=30;fontColor={stroke};{'dashed=1;' if dashed else 'dashed=0;'}"
            if icon else
            f"rounded=0;html=1;fillColor=none;dashed=1;strokeColor={stroke};verticalAlign=top;align=center;fontColor={stroke};fontSize=12;fontStyle=1;"
        )
        return self.add(style, label, x, y, w, h)

    def aws(self, res, label, x, y, color, size=54):
        return self.add(
            f"sketch=0;outlineConnect=0;fontColor=#232F3E;gradientColor=none;fillColor={color};strokeColor=#ffffff;dashed=0;"
            f"verticalLabelPosition=bottom;verticalAlign=top;align=center;html=1;fontSize=11;fontStyle=0;aspect=fixed;"
            f"shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.{res};labelBackgroundColor=#FFFFFF;",
            label, x, y, size, size,
        )

    def person(self, label, x, y):
        return self.add(
            "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fontSize=12;"
            "strokeColor=#343A40;fillColor=#FFFFFF;",
            label, x, y, 30, 56,
        )

    def arrow(self, s, t, label="", color=GREY, dashed=False, points=None, both=False):
        return self.add(
            f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;strokeColor={color};strokeWidth=1.5;"
            f"fontSize=10;labelBackgroundColor=#FFFFFF;{'dashed=1;' if dashed else ''}{'startArrow=block;startFill=1;' if both else ''}",
            label, edge=True, src=s, tgt=t, points=points,
        )

    def line(self, s, t, label=""):
        return self.add(f"endArrow=none;html=1;strokeColor={GREY};fontSize=10;labelBackgroundColor=#FFFFFF;", label, edge=True, src=s, tgt=t)

    def text(self, label, x, y, w=300, h=24, size=11, bold=False, color="#212529", align="left"):
        return self.add(
            f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=middle;fontSize={size};fontColor={color};"
            f"{'fontStyle=1;' if bold else ''}",
            label, x, y, w, h,
        )

    def legend(self, x, y):
        self.text("Legend", x, y, 120, 20, 12, True)
        for i, (c, t) in enumerate([(OURS, "Built in this repo"), (EXT, "Outside system / user tool"),
                                    (DATA, "Data store / queue / cache"), (INFRA, "Hosting / CI / network"),
                                    (RED, "Failure path")]):
            self.add(f"rounded=1;html=1;fillColor={FILL[c]};strokeColor={c};strokeWidth=1.5;", "", x, y + 26 + i * 22, 16, 14)
            self.text(t, x + 24, y + 21 + i * 22, 190, 22, 11)

    def table(self, title, fields, x, y, color=DATA, w=240):
        h = 26 + 16 * len(fields)
        cid = self.add(
            f"swimlane;fontStyle=1;startSize=26;fillColor={FILL.get(color, '#fff')};strokeColor={color};html=1;fontSize=12;",
            title, x, y, w, h,
        )
        self.add("text;html=1;align=left;verticalAlign=top;spacingLeft=6;fontSize=10;whiteSpace=wrap;",
                 "<br>".join(fields), 0, 26, w, h - 26, parent=cid)
        return cid

    def az(self, path, label, x, y, size=50):
        return self.add(
            f"image;aspect=fixed;html=1;points=[];align=center;fontSize=11;image=img/lib/azure2/{path}.svg;"
            "verticalLabelPosition=bottom;verticalAlign=top;labelBackgroundColor=#FFFFFF;",
            label, x, y, size, size,
        )

    def phone(self, label, x, y, color=OURS):
        return self.add(
            f"shape=mxgraph.android.phone2;strokeWidth=2;html=1;fillColor={FILL[color]};strokeColor={color};"
            "verticalLabelPosition=bottom;verticalAlign=top;fontSize=11;whiteSpace=wrap;",
            label, x, y, 50, 90,
        )

    def state(self, label, x, y, color=OURS, w=150, h=50):
        return self.add(
            f"rounded=1;arcSize=30;html=1;whiteSpace=wrap;fillColor={FILL[color]};strokeColor={color};fontSize=11;",
            label, x, y, w, h,
        )

    def dot(self, x, y):
        return self.add("ellipse;html=1;fillColor=#212529;strokeColor=none;", "", x, y, 20, 20)

    def xml(self):
        edges = [c for c in self.cells if 'edge="1"' in c]
        others = [c for c in self.cells if 'edge="1"' not in c]
        body = '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(edges + others)
        return (
            f'<diagram id="{self.key}" name="{escape(self.name)}"><mxGraphModel dx="{self.w}" dy="{self.h}" grid="1" gridSize="10" '
            f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.w}" '
            f'pageHeight="{self.h}" math="0" shadow="0"><root>{body}</root></mxGraphModel></diagram>'
        )


pages = []


def msg(p, xs, a, b, label, y, color="#212529"):
    p.add(f"endArrow=block;endFill=1;html=1;strokeColor={color};fontSize=10;labelBackgroundColor=#FFFFFF;fontColor={color};", label, edge=True)
    p.cells[-1] = p.cells[-1].replace('<mxGeometry relative="1" as="geometry"></mxGeometry>',
        f'<mxGeometry relative="1" as="geometry"><mxPoint x="{xs[a]}" y="{y}" as="sourcePoint"/><mxPoint x="{xs[b]}" y="{y}" as="targetPoint"/></mxGeometry>')


def lifelines(p, cols, top=90, gap=270, x0=60, height=780):
    xs = []
    for i, (n, c) in enumerate(cols):
        x = x0 + i * gap
        xs.append(x + 90)
        p.box(f"<b>{n}</b>", x, top, 180, 40, c)
        p.add(f"line;strokeWidth=1;direction=south;html=1;dashed=1;strokeColor={GREY};", "", x + 89, top + 40, 2, height)
    return xs


# ---------- 1. Context ----------
p = Page("ctx", "1 System context", 1500, 700)
p.title("System context (C4 level 1)", "Four SaaS tools in, one tested warehouse, per-team Power BI out")
srcs = [("Shopify", "orders, customers, products"), ("Stripe", "charges, refunds"), ("HubSpot", "contacts, deals, owners"), ("GA4", "sessions by channel")]
sb = [p.box(f"<b>{n}</b><br>{d}", 60, 120 + i * 120, 240, 70, EXT) for i, (n, d) in enumerate(srcs)]
core = p.box("<b>Modern data stack</b><br>dlt, Polars, dbt, Dagster<br>Snowflake (DuckDB locally)", 520, 260, 320, 110, OURS)
pbi = p.box("<b>Power BI</b><br>semantic model, RLS by team", 1040, 270, 260, 80, EXT)
for b in sb:
    p.arrow(b, core, "API")
p.arrow(core, pbi, "import")
for i, t in enumerate(["Leadership", "Finance", "Marketing", "Sales reps / regional"]):
    pr = p.person(t, 1340, 110 + i * 130)
    p.arrow(pbi, pr, "", dashed=True)
p.legend(560, 470)
pages.append(p)

# ---------- 2. Containers ----------
p = Page("cnt", "2 Containers", 1750, 760)
p.title("Containers (C4 level 2)")
api = p.box("<b>SaaS APIs</b><br>Shopify, Stripe,<br>HubSpot, GA4", 40, 150, 200, 90, EXT)
p.group("Dagster (assets, checks, hourly schedule)", 290, 90, 760, 600, OURS)
dl = p.box("<b>dlt loads</b> x4<br>incremental, merge on key, 429 / Retry-After", 320, 150, 360, 90, OURS)
po = p.box("<b>Polars reconciliation</b><br>orders vs charges, blocking check >= 99%", 320, 330, 360, 90, OURS)
dbtb = p.box("<b>dbt build</b><br>staging -> intermediate -> marts<br>snapshot, contracts, tests", 320, 510, 360, 100, OURS)
chk = p.box("asset checks: dbt tests,<br>freshness 6 h, match rate", 760, 420, 260, 70, INFRA)
wh = p.db("<b>Snowflake</b> / DuckDB<br>raw_*, staging, core,<br>marketing, finance,<br>sales, security", 1140, 290, 240, 170)
pbi = p.box("<b>Power BI</b><br>TMDL model,<br>Team access role", 1480, 330, 230, 90, EXT)
p.arrow(api, dl, "REST")
p.arrow(dl, wh, "raw_*", points=[(1260, 195)])
p.arrow(po, wh, "raw_finance")
p.arrow(dbtb, wh, "marts", points=[(1260, 560)])
p.arrow(dl, po, "then")
p.arrow(po, dbtb, "then")
p.arrow(dbtb, chk, "")
p.arrow(wh, pbi, "import")
p.legend(1480, 520)
pages.append(p)

# ---------- 3. Deployment ----------
p = Page("dep", "3 Deployment", 1500, 680)
p.title("Deployment")
p.group("Production (owner's accounts)", 40, 90, 860, 540, INFRA)
for i, (t, c) in enumerate([("Dagster+ Serverless or a small VM (code location: dlt + Polars + dbt)", OURS), ("Snowflake: RAW, ANALYTICS databases; LOADER, TRANSFORMER, REPORTER roles", DATA),
                             ("Power BI service: dataset refresh after the Dagster run, RLS members by Entra group", EXT), ("Secrets: Shopify, Stripe, HubSpot tokens, GA4 service account", INFRA)]):
    p.box(t, 70, 130 + i * 115, 800, 80, c)
p.group("GitHub Actions", 960, 90, 500, 540, INFRA)
for i, t in enumerate(["pipeline: 20k orders, Dagster run x2 (incremental + snapshot), RLS tests, dbt docs", "semantic-model (Windows): TMDL drift check + Tabular Editor BPA, 71 rules"]):
    p.box(t, 980, 130 + i * 150, 460, 110, INFRA)
pages.append(p)

# ---------- 4. Data flow ----------
p = Page("df", "4 Data flow", 1750, 600)
p.title("Data flow: API to dashboard")
steps = [("APIs", EXT), ("dlt extract<br>(pages, cursor)", OURS), ("raw_* tables<br>(merge on id)", DATA), ("Polars recon", OURS), ("dbt staging<br>(rename, type)", OURS),
         ("intermediate<br>(identity, USD, channel)", OURS), ("marts<br>(star schema)", DATA), ("Power BI<br>(RLS)", EXT)]
bx = [p.box(t, 30 + i * 210, 170, 180, 70, c) for i, (t, c) in enumerate(steps)]
for a, b in zip(bx, bx[1:]):
    p.arrow(a, b, "")
f1 = p.box("test fails: build stops,<br>nothing published", 1050, 340, 220, 60, RED)
f2 = p.box("match rate < 99%:<br>blocking check", 660, 340, 200, 60, RED)
p.arrow(bx[6], f1, "", color=RED)
p.arrow(bx[3], f2, "", color=RED)
pages.append(p)

# ---------- 5. Sequence ----------
p = Page("seq", "5 Sequence", 1700, 900)
p.title("Sequence: hourly run", "Normal path in black, failure paths in red")
xs = lifelines(p, [("Dagster", OURS), ("dlt", OURS), ("Shopify API", EXT), ("Warehouse", DATA), ("Polars", OURS), ("dbt", OURS)], height=760)
msg(p, xs, 0, 1, "materialize load_shopify", 160)
msg(p, xs, 1, 2, "GET orders.json?updated_at_min=cursor", 200)
msg(p, xs, 2, 1, "250 rows + Link rel=next", 240)
msg(p, xs, 1, 3, "merge on id, save cursor", 280)
msg(p, xs, 0, 4, "payment_reconciliation", 320)
msg(p, xs, 4, 3, "replace raw_finance.payment_reconciliation", 360)
msg(p, xs, 0, 5, "dbt build (models + tests as checks)", 400)
msg(p, xs, 5, 3, "incremental fct_orders, snapshot", 440)
p.add(f"rounded=1;arcSize=4;html=1;whiteSpace=wrap;fillColor=none;strokeColor={RED};strokeWidth=1.5;fontSize=12;align=left;verticalAlign=top;spacingLeft=12;spacingTop=6;",
      "<b>alt: failure paths</b>", 40, 490, 1640, 380)
msg(p, xs, 2, 1, "429 + Retry-After: wait, retry", 540, RED)
msg(p, xs, 2, 1, "5xx / timeout: backoff, retry; then step fails, cursor not saved", 585, RED)
msg(p, xs, 4, 0, "match rate < 99%: blocking check fails, dbt does not run", 630, RED)
msg(p, xs, 5, 0, "test fails: downstream models skipped", 675, RED)
msg(p, xs, 0, 3, "freshness check: raw data older than 6 h", 720, RED)
pages.append(p)

# ---------- 6. Use cases ----------
p = Page("uc", "6 Use cases", 1400, 620)
p.title("Use cases")
p.group("Reporting", 260, 90, 900, 480, OURS)
items = [("Revenue, AOV, YoY by region", 290, 130), ("Channel performance and tracking gap", 290, 220), ("Payment fees and reconciliation", 290, 310), ("Wholesale pipeline and win rate", 290, 400),
         ("See only my region / team (RLS)", 740, 170), ("Add a source or model with tests", 740, 270), ("Re-run a failed load safely", 740, 370)]
els = [p.add(f"ellipse;html=1;whiteSpace=wrap;fillColor={FILL[OURS]};strokeColor={OURS};fontSize=11;", t, x, y, 380, 56) for t, x, y in items]
lead = p.person("Leadership", 70, 140)
fin = p.person("Finance", 70, 300)
mkt = p.person("Marketing", 70, 440)
eng = p.person("Data engineer", 1250, 300)
for who, ks in [(lead, [0, 3, 4]), (fin, [2, 4]), (mkt, [1, 4])]:
    for k in ks:
        p.line(who, els[k])
for k in (5, 6):
    p.line(eng, els[k])
pages.append(p)

# ---------- 7. Modules ----------
p = Page("mod", "7 Modules", 1500, 600)
p.title("Modules")
for k, (t, f) in enumerate([("fake_saas/", ["generate.py: seeded universe", "server.py: 4 API contracts"]), ("ingest/", ["sources.py: 4 dlt sources", "reconcile.py: Polars"]),
                            ("orchestration/", ["definitions.py: assets, checks, schedule"])]):
    p.table(t, f, 60, 110 + k * 140, OURS, 380)
for k, (t, f) in enumerate([("transform/models", ["staging (11)", "intermediate (2)", "marts (14)"]), ("transform/tests + snapshots", ["4 singular, 2 unit tests", "snap_hubspot_deals"]),
                            ("powerbi/", ["Commerce.SemanticModel (TMDL)", "generated by scripts/build_tmdl.py"])]):
    p.table(t, f, 540, 110 + k * 140, DATA if k < 2 else EXT, 380)
p.table("tests/", ["test_unit.py", "test_rls.py"], 1020, 110, INFRA, 380)
pages.append(p)

# ---------- 8. ERD ----------
p = Page("erd", "8 ERD", 1600, 700)
p.title("Star schema (marts)")
dd = p.table("dim_date", ["<b>date_key</b>", "date_day, month_start, year"], 60, 110, DATA, 240)
dc = p.table("dim_customer", ["<b>customer_key</b>", "email, country, region", "lifecycle_stage, in_crm"], 60, 300, DATA, 240)
dp = p.table("dim_product", ["<b>product_key</b>", "title, category"], 60, 500, DATA, 240)
fo = p.table("fct_orders", ["<b>order_key</b>", "date_key, customer_key, channel_key", "total_usd, net_revenue_usd, refunded_usd"], 420, 200, OURS, 320)
fl = p.table("fct_order_lines", ["<b>order_line_key</b>", "order_key, product_key, date_key", "quantity, line_amount_usd"], 420, 440, OURS, 320)
ch = p.table("dim_channel", ["<b>channel_key</b>", "source, medium, campaign", "channel_group"], 840, 110, DATA, 260)
ws = p.table("fct_web_sessions_daily", ["date_key, channel_key, region", "sessions, purchases, revenue_usd"], 840, 300, OURS, 300)
pm = p.table("fct_payments", ["<b>payment_key</b>", "order_key, date_key", "amount_usd, fee_usd, reconciliation_status"], 840, 480, OURS, 300)
de = p.table("fct_deals", ["<b>deal_key</b>", "sales_rep_key, region", "deal_stage, amount, is_won"], 1220, 300, OURS, 280)
sr = p.table("dim_sales_rep", ["<b>sales_rep_key</b>", "email, team, region"], 1220, 110, DATA, 280)
sc = p.table("dim_security", ["<b>user_email</b>", "team, region"], 1220, 500, INFRA, 280)
rel = f"edgeStyle=entityRelationEdgeStyle;html=1;endArrow=ERmandOne;startArrow=ERzeroToMany;strokeColor={GREY};"
for a, b in [(fo, dd), (fo, dc), (fl, dp), (fl, fo), (fo, ch), (ws, ch), (pm, fo), (de, sr)]:
    p.add(rel, edge=True, src=a, tgt=b)
pages.append(p)

# ---------- 9. States ----------
p = Page("st", "9 State machine", 1600, 560)
p.title("State machines: a Shopify order and a HubSpot deal")
d1 = p.dot(40, 135)
pa = p.state("paid", 100, 120, EXT)
fu = p.state("fulfilled", 360, 120, OURS)
rf = p.state("refunded", 620, 120, RED)
p.arrow(d1, pa, "")
p.arrow(pa, fu, "1-4 days")
p.arrow(fu, rf, "3%, 5-30 days")
d2 = p.dot(40, 375)
prev = d2
for i, n in enumerate(["appointment", "qualified", "presentation", "decision maker", "contract sent"]):
    s_ = p.state(n, 100 + i * 220, 360, OURS, 180)
    p.arrow(prev, s_, "")
    prev = s_
won = p.state("closed won", 1240, 300, DATA)
lost = p.state("closed lost", 1240, 430, RED)
p.arrow(prev, won, "")
p.arrow(prev, lost, "")
p.legend(1300, 100)
pages.append(p)

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text('<mxfile host="generate_diagrams.py">' + "".join(pg.xml() for pg in pages) + "</mxfile>\n", encoding="utf-8")
print(f"wrote {OUT} ({len(pages)} pages)")
