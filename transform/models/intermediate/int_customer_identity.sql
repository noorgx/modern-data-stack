-- Email is the join key across Shopify and HubSpot.
select c.customer_id, c.email, c.first_name, c.last_name, c.country_code, r.region, c.created_at, c.accepts_marketing,
       h.contact_id as hubspot_contact_id, h.lifecycle_stage, h.analytics_source
from {{ ref('stg_shopify__customers') }} c
left join {{ ref('country_regions') }} r on r.country_code = c.country_code
left join {{ ref('stg_hubspot__contacts') }} h on h.email = c.email
