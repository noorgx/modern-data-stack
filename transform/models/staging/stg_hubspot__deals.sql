select id as deal_id, dealname as deal_name, cast(amount as double) as amount, pipeline, dealstage as deal_stage,
       hubspot_owner_id as owner_id, contact_id, createdate as created_at, closedate as closed_at, hs_lastmodifieddate as updated_at,
       dealstage in ('closedwon', 'closedlost') as is_closed, dealstage = 'closedwon' as is_won
from {{ source('hubspot', 'deals') }}
