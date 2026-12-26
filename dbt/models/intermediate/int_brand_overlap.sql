-- Finds "brands" that are the same company seen through different regional accounts.
-- Brand totals hide it, because each account covers another set of countries. The country rows do
-- not: a shared country shows the same number of orders on nearly every day.
{%- set min_orders = 5 %}          {#- below this, two shops often match by chance #}
{%- set min_shared_days = 180 %}
{%- set min_identical_share = 0.9 %}

with country_day as (

    select brand_id, territory_name, date_day, orders
    from {{ ref('stg_conjura__brand_day') }}
    where not is_rollup
        and orders > {{ min_orders }}

),

compared as (

    select
        mine.brand_id,
        other.brand_id as other_brand_id,
        mine.territory_name,
        count(*) as n_shared_days,
        avg(case when mine.orders = other.orders then 1.0 else 0.0 end) as identical_share
    from country_day as mine
    inner join country_day as other
        on mine.territory_name = other.territory_name
        and mine.date_day = other.date_day
        and mine.brand_id <> other.brand_id
    group by 1, 2, 3
    having count(*) >= {{ min_shared_days }}

)

select
    brand_id,
    other_brand_id,
    count(*) as n_countries_compared,
    sum(n_shared_days) as n_shared_days,
    max(identical_share) as best_identical_share
from compared
group by brand_id, other_brand_id
having max(identical_share) >= {{ min_identical_share }}
