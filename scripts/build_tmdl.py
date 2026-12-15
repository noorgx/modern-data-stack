"""Writes the Power BI semantic model (TMDL) for the Snowflake marts. Tables, columns, measures, relationships and
the team/region security role come from the spec below, so the model and the dbt marts stay in step."""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "powerbi" / "Commerce.SemanticModel"

# table: (snowflake schema.table, description, [(column, source, type, hidden, fmt)])
T = {
    "Date": ("CORE.DIM_DATE", "Calendar, marked as the date table.", [
        ("Date", "DATE_DAY", "dateTime", False, "mm/dd/yyyy"), ("Date Key", "DATE_KEY", "int64", True, None), ("Year", "YEAR", "int64", False, "0"),
        ("Quarter", "QUARTER", "int64", False, "0"), ("Month", "MONTH", "int64", False, "0"), ("Month Start", "MONTH_START", "dateTime", False, "MMMM yyyy")]),
    "Customer": ("CORE.DIM_CUSTOMER", "Shopify customers joined to HubSpot contacts by email.", [
        ("Customer Key", "CUSTOMER_KEY", "int64", True, None), ("Country", "COUNTRY_CODE", "string", False, None), ("Region", "REGION", "string", False, None),
        ("Lifecycle Stage", "LIFECYCLE_STAGE", "string", False, None), ("In CRM", "IN_CRM", "boolean", False, None), ("First Seen", "FIRST_SEEN_DATE", "dateTime", False, "mm/dd/yyyy")]),
    "Product": ("CORE.DIM_PRODUCT", "Products.", [
        ("Product Key", "PRODUCT_KEY", "int64", True, None), ("Product", "TITLE", "string", False, None), ("Category", "CATEGORY", "string", False, None)]),
    "Channel": ("CORE.DIM_CHANNEL", "Traffic source: GA4 default channel grouping from UTM source and medium.", [
        ("Channel Key", "CHANNEL_KEY", "int64", True, None), ("Channel Group", "CHANNEL_GROUP", "string", False, None), ("Source", "UTM_SOURCE", "string", False, None),
        ("Medium", "UTM_MEDIUM", "string", False, None), ("Campaign", "UTM_CAMPAIGN", "string", False, None)]),
    "Orders": ("CORE.FCT_ORDERS", "One row per Shopify order, current state.", [
        ("Date Key", "DATE_KEY", "int64", True, None), ("Customer Key", "CUSTOMER_KEY", "int64", True, None),
        ("Channel Key", "CHANNEL_KEY", "int64", True, None), ("Total USD", "TOTAL_USD", "decimal", True, None),
        ("Net Revenue USD", "NET_REVENUE_USD", "decimal", True, None), ("Refunded USD", "REFUNDED_USD", "decimal", True, None), ("Financial Status", "FINANCIAL_STATUS", "string", False, None)]),
    "Order Lines": ("CORE.FCT_ORDER_LINES", "One row per order line.", [
        ("Product Key", "PRODUCT_KEY", "int64", True, None),
        ("Date Key", "DATE_KEY", "int64", True, None), ("Region", "REGION", "string", True, None), ("Quantity", "QUANTITY", "int64", True, None), ("Line Amount USD", "LINE_AMOUNT_USD", "decimal", True, None)]),
    "Payments": ("FINANCE.FCT_PAYMENTS", "Stripe charges with fees, refunds and reconciliation status.", [
        ("Date Key", "DATE_KEY", "int64", True, None), ("Amount USD", "AMOUNT_USD", "decimal", True, None),
        ("Fee USD", "FEE_USD", "decimal", True, None), ("Reconciliation Status", "RECONCILIATION_STATUS", "string", False, None)]),
    "Web Sessions": ("MARKETING.FCT_WEB_SESSIONS_DAILY", "GA4 sessions per day, channel and country.", [
        ("Date Key", "DATE_KEY", "int64", True, None), ("Channel Key", "CHANNEL_KEY", "int64", True, None), ("Region", "REGION", "string", True, None),
        ("Session Count", "SESSIONS", "int64", True, None), ("Purchases", "PURCHASES", "int64", True, None), ("GA4 Revenue USD", "REVENUE_USD", "decimal", True, None)]),
    "Deals": ("SALES.FCT_DEALS", "HubSpot wholesale deals, current stage.", [
        ("Sales Rep Key", "SALES_REP_KEY", "int64", True, None), ("Created Date Key", "CREATED_DATE_KEY", "int64", True, None),
        ("Region", "REGION", "string", True, None), ("Deal Stage", "DEAL_STAGE", "string", False, None), ("Is Closed", "IS_CLOSED", "boolean", True, None),
        ("Is Won", "IS_WON", "boolean", True, None), ("Amount", "AMOUNT", "decimal", True, None), ("Age Days", "AGE_DAYS", "int64", True, None)]),
    "Sales Rep": ("SALES.DIM_SALES_REP", "HubSpot owners and their regional team.", [
        ("Sales Rep Key", "SALES_REP_KEY", "int64", True, None), ("Sales Rep", "EMAIL", "string", False, None), ("Team", "TEAM", "string", False, None)]),
    "Security": ("SECURITY.DIM_SECURITY", "Sign-in to team and region. Hidden; read by the RLS role.", [
        ("User Email", "USER_EMAIL", "string", True, None), ("Team", "TEAM", "string", True, None), ("Region", "REGION", "string", True, None)]),
}

M = {  # table: [(name, dax, format, folder, description)]
    "Orders": [
        ("Revenue", "SUM ( Orders[Total USD] )", "\\$#,0", "Sales", "Order value in USD incl. tax and shipping."),
        ("Net Revenue", "SUM ( Orders[Net Revenue USD] ) - SUM ( Orders[Refunded USD] )", "\\$#,0", "Sales", "Revenue excl. tax and shipping, minus refunds."),
        ("Order Count", "COUNTROWS ( Orders )", "#,0", "Sales", "Number of orders."),
        ("Avg Order Value", "DIVIDE ( [Revenue], [Order Count] )", "\\$#,0.00", "Sales", "Revenue per order."),
        ("Refund Rate", "DIVIDE ( SUM ( Orders[Refunded USD] ), [Revenue] )", "#,0.0%;-#,0.0%;#,0.0%", "Sales", "Refunded share of revenue."),
        ("Customers", "DISTINCTCOUNT ( Orders[Customer Key] )", "#,0", "Sales", "Distinct buying customers."),
        ("Revenue PY", "CALCULATE ( [Revenue], SAMEPERIODLASTYEAR ( 'Date'[Date] ) )", "\\$#,0", "Sales\\Time", "Same period last year."),
        ("Revenue YoY %", "DIVIDE ( [Revenue] - [Revenue PY], [Revenue PY] )", "#,0.0%;-#,0.0%;#,0.0%", "Sales\\Time", "Growth against the same period last year."),
        ("Revenue YTD", "TOTALYTD ( [Revenue], 'Date'[Date] )", "\\$#,0", "Sales\\Time", "Year to date."),
    ],
    "Order Lines": [
        ("Units", "SUM ( 'Order Lines'[Quantity] )", "#,0", "Products", "Units sold."),
        ("Product Revenue", "SUM ( 'Order Lines'[Line Amount USD] )", "\\$#,0", "Products", "Line revenue in USD before discounts, tax and shipping."),
        ("Avg Selling Price", "DIVIDE ( [Product Revenue], [Units] )", "\\$#,0.00", "Products", "Line revenue per unit."),
    ],
    "Web Sessions": [
        ("GA4 Purchases", "SUM ( 'Web Sessions'[Purchases] )", "#,0", "Marketing", "Purchases as GA4 recorded them."),
        ("Sessions", "SUM ( 'Web Sessions'[Session Count] )", "#,0", "Marketing", "GA4 sessions."),
        ("Conversion Rate", "DIVIDE ( [Order Count], [Sessions] )", "#,0.0%;-#,0.0%;#,0.0%", "Marketing", "Shopify orders per GA4 session."),
        ("GA4 Revenue", "SUM ( 'Web Sessions'[GA4 Revenue USD] )", "\\$#,0", "Marketing", "Purchase revenue as GA4 recorded it."),
        ("Tracking Gap %", "DIVIDE ( [Revenue] - [GA4 Revenue], [Revenue] )", "#,0.0%;-#,0.0%;#,0.0%", "Marketing", "Revenue GA4 did not record: tag loss, consent, ad blockers."),
    ],
    "Payments": [
        ("Charged Amount", "SUM ( Payments[Amount USD] )", "\\$#,0", "Finance", "Stripe charges in USD."),
        ("Processing Fees", "SUM ( Payments[Fee USD] )", "\\$#,0", "Finance", "Stripe fees in USD."),
        ("Fee Rate", "DIVIDE ( [Processing Fees], [Charged Amount] )", "#,0.0%;-#,0.0%;#,0.0%", "Finance", "Fees over charged amount."),
        ("Match Rate", "DIVIDE ( CALCULATE ( COUNTROWS ( Payments ), Payments[Reconciliation Status] = \"matched\" ), COUNTROWS ( Payments ) )",
         "#,0.0%;-#,0.0%;#,0.0%", "Finance", "Charges that reconcile to a Shopify order of the same amount."),
    ],
    "Deals": [
        ("Pipeline", "CALCULATE ( SUM ( Deals[Amount] ), Deals[Is Closed] = FALSE () )", "\\$#,0", "Sales\\Wholesale", "Open deal value."),
        ("Won Amount", "CALCULATE ( SUM ( Deals[Amount] ), Deals[Is Won] = TRUE () )", "\\$#,0", "Sales\\Wholesale", "Closed-won deal value."),
        ("Win Rate", "DIVIDE ( CALCULATE ( COUNTROWS ( Deals ), Deals[Is Won] = TRUE () ), CALCULATE ( COUNTROWS ( Deals ), Deals[Is Closed] = TRUE () ) )",
         "#,0.0%;-#,0.0%;#,0.0%", "Sales\\Wholesale", "Won over closed deals."),
        ("Avg Days to Close", "CALCULATE ( AVERAGE ( Deals[Age Days] ), Deals[Is Closed] = TRUE () )", "#,0.0", "Sales\\Wholesale", "Days from created to closed."),
    ],
}

R = [("Orders", "Date Key", "Date", "Date Key"), ("Orders", "Customer Key", "Customer", "Customer Key"), ("Orders", "Channel Key", "Channel", "Channel Key"),
     ("Order Lines", "Date Key", "Date", "Date Key"), ("Order Lines", "Product Key", "Product", "Product Key"),
     ("Payments", "Date Key", "Date", "Date Key"), ("Web Sessions", "Date Key", "Date", "Date Key"), ("Web Sessions", "Channel Key", "Channel", "Channel Key"),
     ("Deals", "Created Date Key", "Date", "Date Key"), ("Deals", "Sales Rep Key", "Sales Rep", "Sales Rep Key")]

# Dynamic RLS, one role. Region rule on every table with a region; team rule hides whole subject areas.
ME = "Security[User Email] = USERPRINCIPALNAME ()"
REGION_OK = "VAR r = CALCULATETABLE ( VALUES ( Security[Region] ), {me} ) RETURN \"ALL\" IN r || {col} IN r"
TEAM_OK = "NOT ISEMPTY ( CALCULATETABLE ( Security, {me}, Security[Team] IN {{ {teams} }} ) )"
ROLE = {
    "Order Lines": REGION_OK.format(me=ME, col="'Order Lines'[Region]"),
    "Customer": REGION_OK.format(me=ME, col="Customer[Region]"),
    "Web Sessions": TEAM_OK.format(me=ME, teams='"Leadership", "Marketing", "Regional"') + " && " + REGION_OK.format(me=ME, col="'Web Sessions'[Region]").replace("RETURN", "RETURN (") + " )",
    "Deals": TEAM_OK.format(me=ME, teams='"Leadership", "Sales", "Regional"') + " && " + REGION_OK.format(me=ME, col="Deals[Region]").replace("RETURN", "RETURN (") + " )",
    "Payments": TEAM_OK.format(me=ME, teams='"Leadership", "Finance"'),
}


DESC = {  # descriptions for visible columns
    "Date": "Calendar day.", "Year": "Calendar year.", "Quarter": "Quarter number, 1 to 4.", "Month": "Month number, 1 to 12.", "Month Start": "First day of the month.",
    "Country": "Customer country (ISO code).", "Region": "Sales region: NA, EU, UK, APAC.", "Lifecycle Stage": "HubSpot lifecycle stage, or customer when not in the CRM.",
    "In CRM": "Customer exists in HubSpot (same email).", "First Seen": "Customer creation date in Shopify.", "Product": "Product title.", "Category": "Product category.",
    "Channel Group": "GA4 default channel grouping.", "Source": "UTM source.", "Medium": "UTM medium.", "Campaign": "UTM campaign.",
    "Financial Status": "Shopify payment status: paid or refunded.", "Reconciliation Status": "matched, amount_mismatch, missing_charge, orphan_charge or other_gateway.",
    "Deal Stage": "HubSpot pipeline stage.", "Sales Rep": "HubSpot owner email.", "Team": "Regional sales team."}
KEYS = {("Customer", "Customer Key"), ("Product", "Product Key"), ("Channel", "Channel Key"), ("Sales Rep", "Sales Rep Key"), ("Date", "Date Key")}
# Ignored BPA rules (model annotation): REMOVE_ROLES_WITH_NO_MEMBERS (members are assigned in the service),
# ENSURE_TABLES_HAVE_RELATIONSHIPS (Security is read only by the RLS role and must stay unrelated).


def ident(n):
    return f"'{n}'" if " " in n else n


def table_tmdl(name, src, desc, cols):
    out = [f"/// {desc}", f"table {ident(name)}"]
    if name == "Date":
        out.append("\tdataCategory: Time")
    out.append("")
    for (mn, dax, fmt, folder, mdesc) in M.get(name, []):
        out += [f"\t/// {mdesc}", f"\tmeasure {ident(mn)} = {dax}", f"\t\tformatString: {fmt}", f"\t\tdisplayFolder: {folder}", ""]
    for (cn, sc, dt, hidden, fmt) in cols:
        if not hidden and cn in DESC:
            out.append(f"\t/// {DESC[cn]}")
        out.append(f"\tcolumn {ident(cn)}")
        out.append(f"\t\tdataType: {dt}")
        if (name == "Date" and cn == "Date") or (name, cn) in KEYS - {("Date", "Date Key")}:
            out.append("\t\tisKey")
        if cn == "Country":
            out.append("\t\tdataCategory: Country")
        if hidden:
            out.append("\t\tisHidden")
        if fmt:
            out.append(f"\t\tformatString: {fmt}")
        if hidden or (dt in ("int64", "decimal") and cn in ("Year", "Quarter", "Month")):
            out.append("\t\tisAvailableInMdx: false")
        out += ["\t\tsummarizeBy: none", f"\t\tsourceColumn: {sc}", ""]
    schema, tbl = src.split(".")
    out += [f"\tpartition {ident(name)} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
            "\t\t\t\t    Source = Snowflake.Databases(SnowflakeServer, SnowflakeWarehouse, [Implementation = \"2.0\"]),",
            f"\t\t\t\t    Db = Source{{[Name = SnowflakeDatabase, Kind = \"Database\"]}}[Data],",
            f"\t\t\t\t    Sch = Db{{[Name = \"{schema}\", Kind = \"Schema\"]}}[Data],",
            f"\t\t\t\t    Data = Sch{{[Name = \"{tbl}\", Kind = \"Table\"]}}[Data]", "\t\t\t\tin", "\t\t\t\t    Data", ""]
    return "\n".join(out) + "\n"


def main():
    d = OUT / "definition"
    (d / "tables").mkdir(parents=True, exist_ok=True)
    (d / "roles").mkdir(parents=True, exist_ok=True)
    (OUT / "definition.pbism").write_text('{\n  "version": "4.2",\n  "settings": {}\n}\n', encoding="utf-8")
    (d / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1604\n", encoding="utf-8")
    (d / "expressions.tmdl").write_text(
        '/// Snowflake account host, e.g. xy12345.eu-west-1.snowflakecomputing.com\n'
        'expression SnowflakeServer = "todo.snowflakecomputing.com" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\n'
        '/// Virtual warehouse used for refresh\nexpression SnowflakeWarehouse = "REPORTING" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\n'
        '/// Database built by dbt\nexpression SnowflakeDatabase = "ANALYTICS" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n', encoding="utf-8")
    refs = "\n".join(f"ref table {ident(n)}" for n in T)
    (d / "model.tmdl").write_text(
        "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tdiscourageImplicitMeasures\n\tsourceQueryCulture: en-US\n\n"
        '\tannotation BestPracticeAnalyzer_IgnoreRules = {"RuleIDs":["REMOVE_ROLES_WITH_NO_MEMBERS","ENSURE_TABLES_HAVE_RELATIONSHIPS"]}\n\n' + refs + "\n\nref role 'Team access'\n", encoding="utf-8")
    for n, (src, desc, cols) in T.items():
        (d / "tables" / f"{n}.tmdl").write_text(table_tmdl(n, src, desc, cols), encoding="utf-8")
    rel = []
    for (ft, fc, tt, tc) in R:
        rel += [f"relationship {ft.replace(' ', '_').lower()}_{tt.replace(' ', '_').lower()}_{fc.replace(' ', '_').lower()}",
                f"\tfromColumn: {ident(ft)}.{ident(fc)}", f"\ttoColumn: {ident(tt)}.{ident(tc)}", ""]
    (d / "relationships.tmdl").write_text("\n".join(rel), encoding="utf-8")
    role = ["/// One role for everyone. Security maps the sign-in to a team and a region:", "/// region rows filter by Region (ALL sees every region); Customer's filter flows to Orders;",
            "/// Payments only for Leadership and Finance; Deals for Leadership, Sales, Regional; Web Sessions for Leadership, Marketing, Regional.",
            "role 'Team access'", "\tmodelPermission: read", ""]
    for t, expr in ROLE.items():
        role += [f"\ttablePermission {ident(t)} = {expr}", ""]
    (d / "roles" / "Team access.tmdl").write_text("\n".join(role), encoding="utf-8")
    print(f"wrote {OUT}: {len(T)} tables, {sum(len(v) for v in M.values())} measures, {len(R)} relationships, 1 role on {len(ROLE)} tables")


if __name__ == "__main__":
    main()
