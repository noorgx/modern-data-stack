select c.charge_id as payment_key, cast(c.order_id as bigint) as order_key,
       cast(extract(year from c.created_at) * 10000 + extract(month from c.created_at) * 100 + extract(day from c.created_at) as integer) as date_key,
       c.currency, c.amount, c.fee, round(c.amount * fx.usd_per_unit, 2) as amount_usd, round(c.fee * fx.usd_per_unit, 2) as fee_usd,
       coalesce(r.refunded, 0) as refunded, coalesce(rc.status, 'orphan_charge') as reconciliation_status
from {{ ref('stg_stripe__charges') }} c
join {{ ref('fx_rates') }} fx on fx.currency = c.currency
left join (select charge_id, sum(amount) as refunded from {{ ref('stg_stripe__refunds') }} group by 1) r on r.charge_id = c.charge_id
left join {{ ref('stg_finance__payment_reconciliation') }} rc on rc.charge_id = c.charge_id
