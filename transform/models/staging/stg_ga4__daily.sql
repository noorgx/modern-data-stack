select cast(date as date) as session_date, session_source as utm_source, session_medium as utm_medium, session_campaign_name as utm_campaign,
       country as country_code, sessions, total_users as users, purchases, purchase_revenue as revenue_usd
from {{ source('ga4', 'daily') }}
