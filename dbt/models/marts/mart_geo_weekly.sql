-- Input for the geo-test design. Grain: brand x country x complete week.
with sales as (

    select
        brand_id,
        territory_name,
        cast(date_trunc('week', date_day) as date) as week_start_date,
        series_id,
        count(*) as n_days,
        sum(orders) as orders
    from {{ ref('stg_conjura__brand_day') }}
    where not is_rollup
    group by 1, 2, 3, 4

),

meta_spend as (

    select
        classified.series_id,
        cast(date_trunc('week', classified.date_day) as date) as week_start_date,
        sum(classified.spend_local * fx.usd_per_unit) as meta_spend_usd
    from {{ ref('int_channel_day__classified') }} as classified
    inner join {{ ref('seed_fx_monthly') }} as fx
        on classified.currency_code = fx.currency_code
        and date_trunc('month', classified.date_day) = fx.month_start
    where not classified.is_rollup
        and classified.channel_group_key = 'meta'
    group by 1, 2

)

select
    sales.brand_id as brand_key,
    sales.territory_name as territory_key,
    sales.week_start_date,
    cast(sales.orders as bigint) as orders,
    meta_spend.meta_spend_usd
from sales
inner join {{ ref('dim_brand') }} as brand on sales.brand_id = brand.brand_key
inner join meta_spend
    on sales.series_id = meta_spend.series_id
    and sales.week_start_date = meta_spend.week_start_date
where sales.n_days = 7
order by 1, 2, 3
