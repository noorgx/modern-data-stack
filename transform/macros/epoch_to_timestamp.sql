{# Seconds since 1970 to a UTC timestamp: same function name on DuckDB and Snowflake. #}
{% macro epoch_to_timestamp(col) %}to_timestamp({{ col }}){% endmacro %}
