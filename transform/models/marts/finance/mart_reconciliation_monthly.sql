select d.month_start, r.status, count(*) as items, sum(coalesce(r.order_amount, 0)) as order_amount, sum(coalesce(r.charge_amount, 0)) as charge_amount,
       sum(r.difference) as difference
from {{ ref('stg_finance__payment_reconciliation') }} r
left join {{ ref('fct_orders') }} o on o.order_key = r.order_id
left join {{ ref('dim_date') }} d on d.date_key = o.date_key
group by 1, 2
