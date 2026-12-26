-- Known source defect: 675 cells have clicks but no spend. They stay in the data and are reported.
-- The test passes at today's level and fails if new data makes the problem bigger.
{{ config(error_if='>675', warn_if='>675') }}

select brand_id, date_day, channel_key, clicks
from {{ ref('int_channel_day__classified') }}
where is_rollup
    and tracking_gap = 'clicks_without_spend'
