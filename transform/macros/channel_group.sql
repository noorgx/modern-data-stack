{# GA4-style default channel grouping from source/medium. Same rule for GA4 sessions and Shopify orders. #}
{% macro dbt_utils_free_channel_group(source, medium) -%}
case
    when {{ medium }} = 'cpc' then 'Paid Search'
    when {{ medium }} = 'paid_social' then 'Paid Social'
    when {{ medium }} = 'organic' then 'Organic Search'
    when {{ medium }} = 'email' then 'Email'
    when {{ medium }} = 'referral' then 'Referral'
    when {{ source }} = '(direct)' then 'Direct'
    else 'Other'
end
{%- endmacro %}
