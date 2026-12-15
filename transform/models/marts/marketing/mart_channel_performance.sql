-- Monthly by channel: GA4 sessions next to orders and revenue recorded in Shopify (the source of truth for money).
with web as (
    select d.month_start, c.channel_group, sum(w.sessions) as sessions, sum(w.purchases) as ga4_purchases, sum(w.revenue_usd) as ga4_revenue_usd
    from {{ ref('fct_web_sessions_daily') }} w join {{ ref('dim_date') }} d on d.date_key = w.date_key join {{ ref('dim_channel') }} c on c.channel_key = w.channel_key
    group by 1, 2
), shop as (
    select d.month_start, o.channel_group, count(*) as orders, sum(o.total_usd) as revenue_usd, sum(o.refunded_usd) as refunded_usd
    from {{ ref('fct_orders') }} o join {{ ref('dim_date') }} d on d.date_key = o.date_key
    group by 1, 2
)
select coalesce(w.month_start, s.month_start) as month_start, coalesce(w.channel_group, s.channel_group) as channel_group,
       w.sessions, s.orders, s.revenue_usd, s.refunded_usd, w.ga4_purchases, w.ga4_revenue_usd,
       case when w.sessions > 0 then round(1.0 * s.orders / w.sessions, 4) end as conversion_rate
from web w full outer join shop s on s.month_start = w.month_start and s.channel_group = w.channel_group
