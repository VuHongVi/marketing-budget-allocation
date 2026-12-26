-- Grain: brand x country x day, for the 10 businesses that also report countries.
-- A separate fact on purpose: adding these rows to fct_sales_daily would count orders twice.
with country_day as (

    select * from {{ ref('stg_conjura__brand_day') }}
    where not is_rollup

),

fx as (

    select * from {{ ref('seed_fx_monthly') }}

)

select
    country_day.brand_id as brand_key,
    country_day.territory_name as territory_key,
    country_day.date_day,
    country_day.orders,
    country_day.new_orders,
    country_day.net_sales_local * fx.usd_per_unit as net_sales_usd
from country_day
inner join {{ ref('dim_brand') }} as brand on country_day.brand_id = brand.brand_key
inner join fx
    on country_day.currency_code = fx.currency_code
    and date_trunc('month', country_day.date_day) = fx.month_start
order by country_day.brand_id, country_day.territory_name, country_day.date_day
