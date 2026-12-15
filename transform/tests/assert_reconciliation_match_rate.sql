-- Fail the build if fewer than 99% of Stripe-paid orders reconcile: something upstream broke, not normal noise.
select 1 from (
    select sum(case when status = 'matched' then 1 else 0 end) * 1.0 / nullif(count(*), 0) as rate
    from {{ ref('stg_finance__payment_reconciliation') }} where status in ('matched', 'amount_mismatch', 'missing_charge')
) t where rate < 0.99
