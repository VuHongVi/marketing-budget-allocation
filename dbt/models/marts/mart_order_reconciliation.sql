-- From the total most people would report to the orders that really happened.
with classified as (

    select
        brand_day.orders,
        case
            when not brand_day.is_rollup then 'country_rows'
            when profile.is_duplicate then 'duplicate_accounts'
            else 'real'
        end as reason
    from {{ ref('stg_conjura__brand_day') }} as brand_day
    inner join {{ ref('int_brand_profile') }} as profile on brand_day.brand_id = profile.brand_id

),

totals as (

    select
        sum(orders) as every_row,
        sum(case when reason = 'country_rows' then orders else 0 end) as country_rows,
        sum(case when reason = 'duplicate_accounts' then orders else 0 end) as duplicate_accounts,
        sum(case when reason = 'real' then orders else 0 end) as real_orders
    from classified

),

steps as (

    select 1 as step_sort, 'Sum of every row in the file' as step_name, every_row as orders from totals
    union all
    select 2, 'Country rows already inside the total', -country_rows from totals
    union all
    select 3, 'Three accounts of one company', -duplicate_accounts from totals
    union all
    select 4, 'Orders that happened', real_orders from totals

)

select
    cast(step_sort as integer) as step_sort,
    step_name,
    cast(orders as bigint) as orders
from steps
