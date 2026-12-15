{# Stable integer surrogate key from text (BPA: relationship columns should be integers). hash() exists on both engines. #}
{% macro int_key(expr) -%}
  {%- if target.type == 'snowflake' -%} abs(hash({{ expr }})) % 9007199254740991
  {%- else -%} cast(hash({{ expr }}) % 9007199254740991 as bigint)
  {%- endif -%}
{%- endmacro %}
