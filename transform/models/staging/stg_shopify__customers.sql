select id as customer_id, lower(email) as email, first_name, last_name, country_code, created_at, accepts_marketing
from {{ source('shopify', 'customers') }}
