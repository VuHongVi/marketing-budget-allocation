-- One row per brand id in the source: attributes, size, and whether it repeats another brand.
with brand_day as (

    select * from {{ ref('stg_conjura__brand_day') }}

),

fx as (

    select * from {{ ref('seed_fx_monthly') }}

),

attributes as (

    select
        brand_id,
        min(vertical) as vertical,
        min(subvertical) as subvertical,
        min(primary_territory) as primary_territory,
        min(currency_code) as currency_code,
        min(date_day) as first_date,
        max(date_day) as last_date,
        count(*) as n_days
    from brand_day
    where is_rollup
    group by brand_id

),

countries as (

    select brand_id, count(distinct territory_name) as n_countries
    from brand_day
    where not is_rollup
    group by brand_id

),

-- Of two overlapping accounts, keep the one that covers more countries.
ranked_overlap as (

    select
        overlap.brand_id,
        overlap.other_brand_id,
        row_number() over (
            partition by overlap.brand_id
            order by other.n_countries desc, overlap.other_brand_id
        ) as preference
    from {{ ref('int_brand_overlap') }} as overlap
    inner join countries as mine on overlap.brand_id = mine.brand_id
    inner join countries as other on overlap.other_brand_id = other.brand_id
    where other.n_countries > mine.n_countries
        or (other.n_countries = mine.n_countries and overlap.other_brand_id < overlap.brand_id)

),

last_year as (

    select
        brand_day.brand_id,
        sum(brand_day.net_sales_local * fx.usd_per_unit) as net_sales_usd_last_52w
    from brand_day
    inner join attributes on brand_day.brand_id = attributes.brand_id
    inner join fx
        on brand_day.currency_code = fx.currency_code
        and date_trunc('month', brand_day.date_day) = fx.month_start
    where brand_day.is_rollup
        and brand_day.date_day > attributes.last_date - interval 364 day
    group by brand_day.brand_id

)

select
    attributes.brand_id,
    attributes.vertical,
    attributes.subvertical,
    attributes.primary_territory,
    attributes.currency_code,
    attributes.first_date,
    attributes.last_date,
    cast(attributes.n_days as integer) as n_days,
    cast(coalesce(countries.n_countries, 0) as integer) as n_countries_reported,
    last_year.net_sales_usd_last_52w,
    ranked_overlap.other_brand_id as duplicate_of_brand_id,
    ranked_overlap.other_brand_id is not null as is_duplicate
from attributes
inner join last_year on attributes.brand_id = last_year.brand_id
left join countries on attributes.brand_id = countries.brand_id
left join ranked_overlap
    on attributes.brand_id = ranked_overlap.brand_id
    and ranked_overlap.preference = 1
