-- 500 plausible versions of every channel effect. The simulator in the report recomputes the gain in
-- each version, so its interval answers any budget the user types in, not only the ones planned here.
-- Current spend and scale repeat on every row: the simulator then reads one table and needs no join.
select
    cast(draw.draw as integer) as draw_number,
    draw.brand_key,
    draw.channel_group_key,
    draw.slope,
    response.weekly_spend_usd as current_usd,
    response.scale_usd
from {{ source('model_output', 'response_draws') }} as draw
inner join {{ ref('fct_channel_response') }} as response
    on draw.brand_key = response.brand_key and draw.channel_group_key = response.channel_group_key
order by draw_number, draw.brand_key, draw.channel_group_key
