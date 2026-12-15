select id as contact_id, lower(email) as email, firstname as first_name, lastname as last_name, country as country_code,
       lifecyclestage as lifecycle_stage, hs_analytics_source as analytics_source, createdate as created_at, lastmodifieddate as updated_at
from {{ source('hubspot', 'contacts') }}
