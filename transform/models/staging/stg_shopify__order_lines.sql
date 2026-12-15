select l.id as order_line_id, o.id as order_id, l.product_id, l.quantity, l.price as unit_price, l.quantity * l.price as line_amount
from {{ source('shopify', 'orders__line_items') }} l
join {{ source('shopify', 'orders') }} o on o._dlt_id = l._dlt_parent_id
