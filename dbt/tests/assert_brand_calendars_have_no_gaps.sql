-- The model compares each week with the 8 weeks before it, so a missing week would shift the baseline.
with weeks as (

    select
        brand_key,
        week_start_date,
        lag(week_start_date) over (partition by brand_key order by week_start_date) as previous_week
    from {{ ref('mart_model_input_weekly') }}

)

select * from weeks
where previous_week is not null
    and week_start_date <> previous_week + interval 7 day
