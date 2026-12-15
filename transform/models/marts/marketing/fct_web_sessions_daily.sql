select cast(extract(year from session_date) * 10000 + extract(month from session_date) * 100 + extract(day from session_date) as integer) as date_key,
       {{ int_key("utm_source || '|' || utm_medium || '|' || utm_campaign") }} as channel_key,
       g.country_code, r.region, sessions, users, purchases, revenue_usd
from {{ ref('stg_ga4__daily') }} g
left join {{ ref('country_regions') }} r on r.country_code = g.country_code
