-- 200 plausible versions of every channel effect. The Power BI simulator recomputes the gain in each
-- version, so its interval answers any budget the user types in, not only the ones planned here.
select
    cast(draw as integer) as draw_number,
    brand_key,
    channel_group_key,
    slope
from {{ source('model_output', 'response_draws') }}
order by draw_number, brand_key, channel_group_key
