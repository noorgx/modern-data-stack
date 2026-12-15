{# Value of a query-string parameter from a URL, or null. regexp_substr / regexp_extract differ per engine. #}
{% macro url_param(col, name) -%}
  {%- if target.type == 'snowflake' -%}
    nullif(regexp_substr({{ col }}, '[?&]{{ name }}=([^&]*)', 1, 1, 'e', 1), '')
  {%- else -%}
    nullif(regexp_extract({{ col }}, '[?&]{{ name }}=([^&]*)', 1), '')
  {%- endif -%}
{%- endmacro %}
