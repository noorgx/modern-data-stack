# 6. Power BI: TMDL from a spec, one dynamic RLS role

Date: 2026-12-15. Status: accepted.

## Decision
- scripts/build_tmdl.py writes the semantic model (11 tables, 25 measures, 10 relationships, Snowflake import partitions
  with server/warehouse/database parameters). CI regenerates it and fails on drift.
- One role, `Team access`: Security (from the dbt seed) maps USERPRINCIPALNAME() to team and region. Region filters on
  Customer (flows to Orders), Order Lines, Web Sessions, Deals; Payments only for Leadership and Finance; Deals for
  Leadership, Sales, Regional; Web Sessions for Leadership, Marketing, Regional.
- Tabular Editor BPA with Microsoft's 71 rules: 0 issues. Two rules ignored with reasons in model.tmdl.
- tests/test_rls.py applies the same rules to the warehouse and checks each person's view.
