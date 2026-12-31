-- How much of the regression effect is left at real switches, when a channel nearly stops or comes back.
with definitions as (

    unpivot (
        select window_weeks, other_channels_tolerance, search, shopping_pmax, meta
        from {{ source('model_output', 'switch_sensitivity') }}
    )
    on search, shopping_pmax, meta
    into name channel_group_key value ratio

),

ranges as (

    select
        channel_group_key,
        min(ratio) as lowest_ratio_any_definition,
        max(ratio) as highest_ratio_any_definition
    from definitions
    group by channel_group_key

)

select
    ratios.channel_group_key,
    cast(ratios.n_switches as integer) as n_switches,
    ratios.own_ratio,
    ratios.ratio as calibration_ratio,
    ratios.ratio_low,
    ratios.ratio_high,
    ranges.lowest_ratio_any_definition,
    ranges.highest_ratio_any_definition
from {{ source('model_output', 'switch_ratios') }} as ratios
inner join ranges on ratios.channel_group_key = ranges.channel_group_key
order by ratios.channel_group_key
