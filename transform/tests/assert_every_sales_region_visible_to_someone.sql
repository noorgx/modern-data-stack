-- Each sales region that owns deals must be visible to at least one Power BI user (its own rule or ALL).
select distinct r.region from {{ ref('dim_sales_rep') }} r
where not exists (select 1 from {{ ref('dim_security') }} s where s.region in (r.region, 'ALL'))
