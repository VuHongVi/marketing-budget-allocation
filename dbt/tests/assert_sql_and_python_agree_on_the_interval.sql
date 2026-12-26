-- The gain in every version is computed twice, in Python (fct_plan_gain, mart_portfolio_gain) and in
-- SQL (fct_plan_gain_draw). Both must give the same 95% interval, to the cent.
with sql_draws as (

    select shift_cap_key, draw_number, sum(gain_usd) as gain_usd
    from {{ ref('fct_plan_gain_draw') }}
    group by shift_cap_key, draw_number

),

sql_interval as (

    select
        shift_cap_key,
        quantile_cont(gain_usd, 0.025) as low,
        quantile_cont(gain_usd, 0.975) as high
    from sql_draws
    group by shift_cap_key

)

select python.shift_cap_key, python.gain_low_usd, sql_interval.low, python.gain_high_usd, sql_interval.high
from {{ ref('mart_portfolio_gain') }} as python
left join sql_interval on python.shift_cap_key = sql_interval.shift_cap_key
where python.strategy_key = 'brand_plan'
    and (
        sql_interval.low is null
        or abs(python.gain_low_usd - sql_interval.low) > 0.01
        or abs(python.gain_high_usd - sql_interval.high) > 0.01
    )
