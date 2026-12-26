-- An inner join to the exchange-rate seed silently drops every row whose currency is missing there.
-- That happened during development: 6,952 country rows in CAD, CHF, HKD, NOK and SEK disappeared.
with staged as (

    select
        count(*) filter (where brand_day.is_rollup) as n_brand_days,
        count(*) filter (where not brand_day.is_rollup) as n_country_days
    from {{ ref('stg_conjura__brand_day') }} as brand_day
    inner join {{ ref('int_brand_profile') }} as profile on brand_day.brand_id = profile.brand_id
    where not profile.is_duplicate

),

facts as (

    select
        (select count(*) from {{ ref('fct_sales_daily') }}) as n_brand_days,
        (select count(*) from {{ ref('fct_geo_sales_daily') }}) as n_country_days

)

select staged.*, facts.n_brand_days as fact_brand_days, facts.n_country_days as fact_country_days
from staged
cross join facts
where staged.n_brand_days <> facts.n_brand_days
    or staged.n_country_days <> facts.n_country_days
