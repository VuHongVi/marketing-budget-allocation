-- Why is a spend cell empty? The answer decides whether zero is a fact or a guess.
--   never_used      the brand never ran this channel              -> true zero
--   outside_active  before the first or after the last spend day  -> true zero
--   paused          inside the active period, no spend that day   -> zero, checked against clicks
--   active          spend above zero
with channel_day as (

    select * from {{ ref('stg_conjura__channel_day') }}

),

-- A window keeps the rule in one place. It is not faster: DuckDB turns it into the same plan as a
-- GROUP BY plus self-join (measured in docs/performance.md).
with_window as (

    select
        *,
        min(case when spend_local > 0 then date_day end) over series_channel as first_spend_date,
        max(case when spend_local > 0 then date_day end) over series_channel as last_spend_date
    from channel_day
    window series_channel as (partition by series_id, channel_key)

)

select
    series_id,
    brand_id,
    is_rollup,
    date_day,
    currency_code,
    channel_key,
    channel_group_key,
    coalesce(spend_local, 0) as spend_local,
    coalesce(clicks, 0) as clicks,
    coalesce(impressions, 0) as impressions,
    spend_local is null as is_spend_missing,
    case
        when spend_local > 0 then 'active'
        when first_spend_date is null then 'never_used'
        when date_day < first_spend_date or date_day > last_spend_date then 'outside_active'
        else 'paused'
    end as spend_status,
    case
        when spend_local > 0 and coalesce(clicks, 0) = 0 then 'spend_without_clicks'
        when coalesce(spend_local, 0) = 0 and clicks > 0 then 'clicks_without_spend'
        else 'none'
    end as tracking_gap
from with_window
