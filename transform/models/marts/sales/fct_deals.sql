select d.deal_id as deal_key, cast(d.owner_id as bigint) as sales_rep_key, r.region,
       cast(extract(year from d.created_at) * 10000 + extract(month from d.created_at) * 100 + extract(day from d.created_at) as integer) as created_date_key,
       d.deal_stage, d.is_closed, d.is_won, d.amount, d.created_at, d.closed_at,
       {{ dbt.datediff('d.created_at', 'coalesce(d.closed_at, d.updated_at)', 'day') }} as age_days
from {{ ref('stg_hubspot__deals') }} d
left join {{ ref('stg_hubspot__owners') }} r on r.owner_id = d.owner_id
