-- One row per order with USD amounts and the channel it came from (first-party attribution from the landing page UTM).
select
    o.*,
    fx.usd_per_unit,
    round(o.total_price * fx.usd_per_unit, 2) as total_usd,
    round((o.total_price - o.total_tax - o.total_shipping) * fx.usd_per_unit, 2) as net_revenue_usd,
    round(o.refunded_amount * fx.usd_per_unit, 2) as refunded_usd,
    {{ dbt_utils_free_channel_group('o.utm_source', 'o.utm_medium') }} as channel_group
from {{ ref('stg_shopify__orders') }} o
join {{ ref('fx_rates') }} fx on fx.currency = o.currency
