select id as charge_id, {{ epoch_to_timestamp('created') }} as created_at, upper(currency) as currency, amount / 100.0 as amount,
       balance_transaction__fee / 100.0 as fee, status, lower(billing_details__email) as email,
       try_cast(metadata__shopify_order_id as bigint) as order_id
from {{ source('stripe', 'charges') }}
