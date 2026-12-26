-- What the next dollar brings. Grain: business x channel group in use.
select
    brand_key,
    channel_group_key,
    is_movable,
    weekly_spend_usd,
    spend_share,
    scale_usd,
    slope,
    slope_before_calibration,
    marginal_roas,
    marginal_roas_low,
    marginal_roas_high
from {{ source('model_output', 'channel_response') }}
order by brand_key, channel_group_key
