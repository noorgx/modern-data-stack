{{ config(materialized='incremental', unique_key='order_key', incremental_strategy='delete+insert', on_schema_change='fail') }}
-- Grain: one order (current state). Incremental: re-processes orders changed since the last build (refunds, fulfilment).
select
    cast(o.order_id as bigint) as order_key,
    o.order_name,
    cast(extract(year from o.created_at) * 10000 + extract(month from o.created_at) * 100 + extract(day from o.created_at) as integer) as date_key,
    cast(o.customer_id as bigint) as customer_key,
    {{ int_key("o.utm_source || '|' || o.utm_medium || '|' || o.utm_campaign") }} as channel_key,
    c.region,
    o.currency, o.total_price, o.total_usd, o.net_revenue_usd, o.refunded_usd,
    o.financial_status, o.fulfillment_status, o.gateway, o.channel_group,
    o.created_at, o.updated_at
from {{ ref('int_orders_enriched') }} o
left join {{ ref('int_customer_identity') }} c on c.customer_id = o.customer_id
{% if is_incremental() %}
where o.updated_at > (select max(updated_at) from {{ this }})
{% endif %}
