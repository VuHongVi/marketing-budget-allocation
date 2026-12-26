{#- The source has 27 columns for 9 channels x 3 metrics. This model turns them into rows.

    A cross join to the channel seed reads the source once and takes its channel list from the seed.
    The usual UNION ALL of nine SELECTs reads it nine times (measured in docs/performance.md). -#}
{%- set paid_channels = var('paid_channels') -%}

with source as (

    select * from {{ source('raw', 'conjura_mmm_daily') }}

),

channels as (

    select channel_key, channel_group_key from {{ ref('seed_channels') }}

)

select
    source.mmm_timeseries_id as series_id,
    source.organisation_id as brand_id,
    source.territory_name = 'All Territories' as is_rollup,
    cast(source.date_day as date) as date_day,
    source.currency_code as currency_code,
    channels.channel_key,
    channels.channel_group_key,
    {%- for metric, type in [('spend', 'double'), ('clicks', 'bigint'), ('impressions', 'bigint')] %}
    case channels.channel_key
        {%- for channel in paid_channels %}
        when '{{ channel }}' then cast(source.{{ channel }}_{{ metric }} as {{ type }})
        {%- endfor %}
    end as {{ 'spend_local' if metric == 'spend' else metric }}{{ ',' if not loop.last }}
    {%- endfor %}
from source
cross join channels
