-- The proof that 'All Territories' contains the countries: on no brand-day do the countries add up
-- to more orders than the roll-up. If this ever fails, dropping country rows would lose sales.
with country_day as (

    select brand_key, date_day, sum(orders) as country_orders
    from {{ ref('fct_geo_sales_daily') }}
    group by brand_key, date_day

)

select country_day.*, sales.orders as rollup_orders
from country_day
left join {{ ref('fct_sales_daily') }} as sales
    on country_day.brand_key = sales.brand_key
    and country_day.date_day = sales.date_day
where sales.orders is null
    or country_day.country_orders > sales.orders
