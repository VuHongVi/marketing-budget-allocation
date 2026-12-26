-- The only table the Python model reads. Grain: brand x complete week.
with weeks as (

    select * from {{ ref('int_brand_week') }}

),

fx as (

    select * from {{ ref('seed_fx_monthly') }}

)

select
    weeks.brand_id as brand_key,
    weeks.week_start_date,
    cast(row_number() over (partition by weeks.brand_id order by weeks.week_start_date) as integer)
        as week_index,
    cast(count(*) over (partition by weeks.brand_id) as integer) as n_weeks,
    cast(row_number() over (partition by weeks.brand_id order by weeks.week_start_date desc) as integer)
        as weeks_from_end,
    cast(weeks.orders as bigint) as orders,
    cast(weeks.new_orders as bigint) as new_orders,
    weeks.net_sales_local,
    weeks.gross_sales_local,
    weeks.discount_local / nullif(weeks.gross_sales_local, 0) as discount_rate,
    cast(weeks.unpaid_visits as bigint) as unpaid_visits,
    {%- for group in var('channel_groups') %}
    weeks.spend_{{ group }}_local,
    {%- endfor %}
    fx.usd_per_unit
from weeks
inner join {{ ref('dim_brand') }} as brand on weeks.brand_id = brand.brand_key
inner join fx
    on weeks.currency_code = fx.currency_code
    and date_trunc('month', weeks.week_start_date) = fx.month_start
order by weeks.brand_id, weeks.week_start_date
