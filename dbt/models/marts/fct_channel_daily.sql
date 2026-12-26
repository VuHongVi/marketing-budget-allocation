-- Grain: brand x day x channel, for days with spend, clicks or impressions.
-- Incremental: ad platforms restate recent days, so each run replaces a trailing window.
{{ config(
    materialized='incremental',
    incremental_strategy='delete+insert',
    unique_key=['brand_key', 'date_day', 'channel_key'],
    on_schema_change='fail'
) }}

with classified as (

    select * from {{ ref('int_channel_day__classified') }}
    where is_rollup
        and (spend_local > 0 or clicks > 0 or impressions > 0)
        {% if is_incremental() %}
        and date_day > (select max(date_day) from {{ this }}) - interval {{ var('lookback_days') }} day
        {% endif %}

),

fx as (

    select * from {{ ref('seed_fx_monthly') }}

)

select
    classified.brand_id as brand_key,
    classified.date_day,
    classified.channel_key,
    classified.channel_group_key,
    classified.spend_local * fx.usd_per_unit as spend_usd,
    classified.clicks,
    classified.impressions,
    classified.tracking_gap
from classified
inner join {{ ref('dim_brand') }} as brand on classified.brand_id = brand.brand_key
inner join fx
    on classified.currency_code = fx.currency_code
    and date_trunc('month', classified.date_day) = fx.month_start
order by classified.brand_id, classified.date_day, classified.channel_key
