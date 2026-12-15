select recon_key, order_id, charge_id, order_currency, order_cents / 100.0 as order_amount, charge_cents / 100.0 as charge_amount,
       fee_cents / 100.0 as fee, difference_cents / 100.0 as difference, status
from {{ source('finance', 'payment_reconciliation') }}
