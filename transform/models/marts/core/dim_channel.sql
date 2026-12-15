{{ config(contract={'enforced': true}) }}
-- Every source/medium/campaign seen on either side (orders or sessions).
with all_channels as (
    select utm_source, utm_medium, utm_campaign from {{ ref('stg_shopify__orders') }}
    union
    select utm_source, utm_medium, utm_campaign from {{ ref('stg_ga4__daily') }}
)
select {{ int_key("utm_source || '|' || utm_medium || '|' || utm_campaign") }} as channel_key, utm_source, utm_medium, utm_campaign,
       {{ dbt_utils_free_channel_group('utm_source', 'utm_medium') }} as channel_group
from all_channels
