select l.order_line_id as order_line_key, cast(l.order_id as bigint) as order_key, cast(l.product_id as bigint) as product_key,
       o.date_key, o.region, l.quantity, l.unit_price, l.line_amount, round(l.line_amount * fx.usd_per_unit, 2) as line_amount_usd
from {{ ref('stg_shopify__order_lines') }} l
join {{ ref('fct_orders') }} o on o.order_key = l.order_id
join {{ ref('fx_rates') }} fx on fx.currency = o.currency
