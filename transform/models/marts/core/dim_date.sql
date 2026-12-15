{{ config(contract={'enforced': true}) }}
-- 2024-01-01 .. 2027-12-31 from a digits cross join: portable (no generate_series / generator()).
with digits as (select * from (values (0),(1),(2),(3),(4),(5),(6),(7),(8),(9)) as t(d)),
n as (select a.d + 10 * b.d + 100 * c.d + 1000 * e.d as i from digits a cross join digits b cross join digits c cross join digits e),
days as (select {{ dbt.dateadd('day', 'i', "cast('2024-01-01' as date)") }} as d from n where i < 1461)
select
    cast(d as date) as date_day,
    cast(extract(year from d) * 10000 + extract(month from d) * 100 + extract(day from d) as integer) as date_key,
    cast(extract(year from d) as integer) as year,
    cast(extract(quarter from d) as integer) as quarter,
    cast(extract(month from d) as integer) as month,
    cast({{ dbt.date_trunc('month', 'd') }} as date) as month_start,
    cast(extract(dayofweek from d) as integer) as day_of_week
from days
