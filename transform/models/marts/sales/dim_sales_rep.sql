select cast(owner_id as bigint) as sales_rep_key, email, team, region from {{ ref('stg_hubspot__owners') }}
