-- Spend per channel must survive the unpivot, the classification and the incremental fact.
-- Compared in local currency per brand, so an exchange-rate change cannot hide a lost row.
with raw_spend as (

    {% for channel in var('paid_channels') %}
    select
        '{{ channel }}' as channel_key,
        sum(coalesce(cast({{ channel }}_spend as double), 0)) as spend_local
    from {{ source('raw', 'conjura_mmm_daily') }}
    where territory_name = 'All Territories'
        and organisation_id in (select brand_key from {{ ref('dim_brand') }})
    {% if not loop.last %}union all{% endif %}
    {% endfor %}

),

fact_spend as (

    select
        channel_daily.channel_key,
        sum(channel_daily.spend_usd / fx.usd_per_unit) as spend_local
    from {{ ref('fct_channel_daily') }} as channel_daily
    inner join {{ ref('dim_brand') }} as brand on channel_daily.brand_key = brand.brand_key
    inner join {{ ref('seed_fx_monthly') }} as fx
        on brand.currency_code = fx.currency_code
        and date_trunc('month', channel_daily.date_day) = fx.month_start
    group by channel_daily.channel_key

)

select raw_spend.channel_key, raw_spend.spend_local as raw_local, fact_spend.spend_local as fact_local
from raw_spend
left join fact_spend on raw_spend.channel_key = fact_spend.channel_key
where fact_spend.spend_local is null
    or abs(raw_spend.spend_local - fact_spend.spend_local) > 0.01
