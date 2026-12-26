-- The natural experiments. Grain: one switch of one channel in one business.
select
    brand_key,
    channel_group_key,
    cast(switch_week_start_date as date) as switch_week_start_date,
    direction,
    observed_change,
    regression_change,
    trend_before
from {{ source('model_output', 'switches') }}
order by switch_week_start_date, brand_key, channel_group_key
