select id as product_id, title, product_type as category, price as list_price_usd from {{ source('shopify', 'products') }}
