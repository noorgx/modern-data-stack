-- Built from the SCD2 snapshot: how long deals sat in each stage.
select deal_id as deal_key, deal_stage, dbt_valid_from as entered_at, dbt_valid_to as left_at,
       {{ dbt.datediff('dbt_valid_from', "coalesce(dbt_valid_to, " ~ dbt.current_timestamp() ~ ")", 'day') }} as days_in_stage
from {{ ref('snap_hubspot_deals') }}
