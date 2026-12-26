-- All businesses together. Kept apart from fct_plan_gain because intervals do not add up: the 95%
-- range of a sum is narrower than the sum of 90 ranges.
select
    strategy as strategy_key,
    cast(round(shift_cap * 100) as integer) as shift_cap_key,
    weekly_moved_usd,
    cast(n_brands_moved as integer) as n_brands_moved,
    cast(n_brands_losing as integer) as n_brands_losing,
    weekly_gain_usd,
    gain_low_usd,
    gain_high_usd,
    unseen_gain_usd,
    unseen_low_usd,
    unseen_high_usd,
    unseen_share_brands_positive
from {{ source('model_output', 'portfolio_gain') }}
order by strategy_key, shift_cap_key
