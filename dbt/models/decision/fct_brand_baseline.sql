-- The average week each decision starts from: the last 52 complete weeks of every business.
select
    brand_key,
    cast(planning_start_date as date) as planning_start_date,
    cast(planning_weeks as integer) as planning_weeks,
    weekly_orders,
    weekly_net_sales_usd,
    weekly_spend_usd
from {{ source('model_output', 'brand_baseline') }}
order by brand_key
