-- GA4 purchase revenue should be within 2% of Shopify revenue per month. Larger gaps: tracking broke.
select month_start, ga4, shop from (
    select month_start, sum(ga4_revenue_usd) as ga4, sum(revenue_usd) as shop from {{ ref('mart_channel_performance') }} group by 1
) t where shop > 0 and abs(ga4 - shop) / shop > 0.02
