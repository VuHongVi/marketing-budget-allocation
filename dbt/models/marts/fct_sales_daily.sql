-- Grain: brand x day. Only the 'All Territories' series of the 90 real businesses, so no order is
-- counted twice: neither through country rows nor through duplicate accounts.
with brand_day as (

    select * from {{ ref('stg_conjura__brand_day') }}
    where is_rollup

),

fx as (

    select * from {{ ref('seed_fx_monthly') }}

)

select
    brand_day.brand_id as brand_key,
    brand_day.date_day,
    brand_day.orders,
    brand_day.new_orders,
    brand_day.units,
    brand_day.gross_sales_local * fx.usd_per_unit as gross_sales_usd,
    brand_day.discount_local * fx.usd_per_unit as discount_usd,
    brand_day.net_sales_local * fx.usd_per_unit as net_sales_usd,
    brand_day.new_net_sales_local * fx.usd_per_unit as new_net_sales_usd,
    coalesce(brand_day.organic_search_clicks, 0) + coalesce(brand_day.direct_clicks, 0) as unpaid_visits
from brand_day
inner join {{ ref('dim_brand') }} as brand on brand_day.brand_id = brand.brand_key
inner join fx
    on brand_day.currency_code = fx.currency_code
    and date_trunc('month', brand_day.date_day) = fx.month_start
-- Physical order gives DuckDB and Parquet tight min/max statistics per row group.
order by brand_day.brand_id, brand_day.date_day
