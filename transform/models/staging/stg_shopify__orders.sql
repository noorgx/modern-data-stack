select
    id as order_id, name as order_name, customer_id, lower(email) as email, created_at, updated_at, processed_at,
    currency, subtotal_price, total_discounts, total_shipping, total_tax, total_price, refunded_amount,
    gateway, financial_status, fulfillment_status, landing_site,
    coalesce({{ url_param('landing_site', 'utm_source') }}, '(direct)') as utm_source,
    coalesce({{ url_param('landing_site', 'utm_medium') }}, '(none)') as utm_medium,
    coalesce({{ url_param('landing_site', 'utm_campaign') }}, '(direct)') as utm_campaign,
    _dlt_id
from {{ source('shopify', 'orders') }}
