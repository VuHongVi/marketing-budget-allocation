-- The recommended weekly budget. Grain: business x movable channel group x cap.
select
    brand_key,
    channel_group_key,
    cast(round(shift_cap * 100) as integer) as shift_cap_key,
    current_usd,
    planned_usd,
    planned_usd - current_usd as change_usd
from {{ source('model_output', 'budget_plan') }}
order by brand_key, channel_group_key, shift_cap_key
