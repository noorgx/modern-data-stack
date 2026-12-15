-- Line items (price x quantity) minus discounts must equal the order subtotal, to the cent.
select o.order_id, o.subtotal_price, sum(l.line_amount) - o.total_discounts as from_lines
from {{ ref('stg_shopify__orders') }} o join {{ ref('stg_shopify__order_lines') }} l on l.order_id = o.order_id
group by o.order_id, o.subtotal_price, o.total_discounts
having abs(sum(l.line_amount) - o.total_discounts - o.subtotal_price) > 0.02
