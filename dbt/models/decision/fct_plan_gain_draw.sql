-- What the plan would bring in each of the 500 versions of the effects. Any interval in the report is
-- a percentile over these versions, for one business or for any group of businesses.
-- Grain: draw x business x cap. Businesses that the plan leaves alone have no rows.
select
    draw.draw_number,
    plan.brand_key,
    plan.shift_cap_key,
    -- Sales follow (1 + spend / scale) ^ slope in every channel, and the channels multiply.
    any_value(baseline.weekly_net_sales_usd) * (
        exp(sum(draw.slope * ln(
            (response.scale_usd + plan.planned_usd) / (response.scale_usd + plan.current_usd)
        ))) - 1
    ) as gain_usd
from {{ ref('fct_budget_plan') }} as plan
inner join {{ ref('fct_channel_response') }} as response
    on plan.brand_key = response.brand_key and plan.channel_group_key = response.channel_group_key
inner join {{ ref('fct_brand_baseline') }} as baseline on plan.brand_key = baseline.brand_key
inner join {{ ref('fct_response_draw') }} as draw
    on plan.brand_key = draw.brand_key and plan.channel_group_key = draw.channel_group_key
group by draw.draw_number, plan.brand_key, plan.shift_cap_key
having max(abs(plan.change_usd)) > 0.005
