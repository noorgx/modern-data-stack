select id as refund_id, charge as charge_id, {{ epoch_to_timestamp('created') }} as created_at, upper(currency) as currency, amount / 100.0 as amount, status
from {{ source('stripe', 'refunds') }}
