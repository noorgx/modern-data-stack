{{ config(contract={'enforced': true}) }}
select cast(customer_id as bigint) as customer_key, email, first_name, last_name, country_code, coalesce(region, 'Unknown') as region,
       cast(created_at as date) as first_seen_date, coalesce(lifecycle_stage, 'customer') as lifecycle_stage,
       hubspot_contact_id is not null as in_crm, accepts_marketing
from {{ ref('int_customer_identity') }}
