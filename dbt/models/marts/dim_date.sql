with bounds as (

    select
        date_trunc('year', min(date_day)) as start_date,
        date_trunc('year', max(date_day)) + interval 1 year - interval 1 day as end_date
    from {{ ref('stg_conjura__brand_day') }}

),

days as (

    select cast(unnest(generate_series(start_date, end_date, interval 1 day)) as date) as date_day
    from bounds

)

select
    date_day,
    cast(date_trunc('week', date_day) as date) as week_start_date,
    cast(date_trunc('month', date_day) as date) as month_start_date,
    strftime(date_day, '%b %Y') as month_label,
    cast(date_trunc('quarter', date_day) as date) as quarter_start_date,
    cast(year(date_day) as varchar) || ' Q' || cast(quarter(date_day) as varchar) as quarter_label,
    cast(year(date_day) as integer) as calendar_year,
    cast(month(date_day) as integer) as month_number,
    cast(isodow(date_day) as integer) as weekday_number,
    month(date_day) in (11, 12) as is_peak_season
from days
