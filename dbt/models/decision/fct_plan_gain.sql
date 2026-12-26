-- Extra weekly net sales. Grain: business x strategy x cap.
select
    brand_key,
    strategy as strategy_key,
    cast(round(shift_cap * 100) as integer) as shift_cap_key,
    weekly_gain_usd,
    gain_low_usd,
    gain_high_usd
from {{ source('model_output', 'plan_gain') }}
order by brand_key, strategy_key, shift_cap_key
