-- Every channel cell of the brand-level series, by the reason it is empty or filled.
select
    channel_key,
    spend_status,
    count(*) as n_cells,
    sum(cast(is_spend_missing as integer)) as n_missing_cells,
    sum(case when tracking_gap = 'clicks_without_spend' then 1 else 0 end) as n_clicks_without_spend,
    sum(case when tracking_gap = 'spend_without_clicks' then 1 else 0 end) as n_spend_without_clicks
from {{ ref('int_channel_day__classified') }} as classified
inner join {{ ref('dim_brand') }} as brand on classified.brand_id = brand.brand_key
where is_rollup
group by channel_key, spend_status
