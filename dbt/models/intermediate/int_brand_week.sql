-- Complete Monday-to-Sunday weeks per brand, in the brand's own currency.
-- Local currency on purpose: in US dollars, an exchange-rate move would look like a sales change.
with brand_day as (

    select * from {{ ref('stg_conjura__brand_day') }}
    where is_rollup

),

spend_day as (

    select brand_id, date_day, channel_group_key, sum(spend_local) as spend_local
    from {{ ref('int_channel_day__classified') }}
    where is_rollup
    group by brand_id, date_day, channel_group_key

),

sales as (

    select
        brand_id,
        cast(date_trunc('week', date_day) as date) as week_start_date,
        min(currency_code) as currency_code,
        count(*) as n_days,
        sum(orders) as orders,
        sum(new_orders) as new_orders,
        sum(gross_sales_local) as gross_sales_local,
        sum(discount_local) as discount_local,
        sum(net_sales_local) as net_sales_local,
        sum(coalesce(organic_search_clicks, 0) + coalesce(direct_clicks, 0)) as unpaid_visits
    from brand_day
    group by 1, 2

),

spend as (

    select
        brand_id,
        cast(date_trunc('week', date_day) as date) as week_start_date,
        {%- for group in var('channel_groups') %}
        sum(case when channel_group_key = '{{ group }}' then spend_local else 0 end)
            as spend_{{ group }}_local{{ ',' if not loop.last }}
        {%- endfor %}
    from spend_day
    group by 1, 2

)

select
    sales.*,
    spend.* exclude (brand_id, week_start_date)
from sales
inner join spend
    on sales.brand_id = spend.brand_id
    and sales.week_start_date = spend.week_start_date
where sales.n_days = 7
