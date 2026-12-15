select id as owner_id, lower(email) as email, team, case team when 'Sales NA' then 'NA' when 'Sales EU' then 'EU' when 'Sales UK' then 'UK' when 'Sales APAC' then 'APAC' end as region
from {{ source('hubspot', 'owners') }}
