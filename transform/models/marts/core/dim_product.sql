{{ config(contract={'enforced': true}) }}
select cast(product_id as bigint) as product_key, title, category, list_price_usd from {{ ref('stg_shopify__products') }}
