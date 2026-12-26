-- Could a test in this country prove the Meta estimate wrong? Grain: business x country x length.
select
    brand_key,
    territory_key,
    cast(test_weeks as integer) as test_weeks,
    cast(n_replays as integer) as n_replays,
    cast(n_control_countries as integer) as n_control_countries,
    weekly_orders,
    weekly_meta_spend_usd,
    weekly_sales_at_risk_usd,
    minimum_detectable_drop,
    expected_drop,
    power
from {{ source('model_output', 'geo_test_design') }}
order by brand_key, territory_key, test_weeks
