-- One row per time series and day: the exact grain of the source file, typed and renamed.
with source as (

    select * from {{ source('raw', 'conjura_mmm_daily') }}

),

typed as (

    select
        mmm_timeseries_id as series_id,
        organisation_id as brand_id,
        organisation_vertical as vertical,
        organisation_subvertical as subvertical,
        organisation_primary_territory_name as primary_territory,
        territory_name as territory_name,  -- upper case in the file, like the currency code
        -- 'All Territories' already contains the country rows, so the two are never summed together.
        territory_name = 'All Territories' as is_rollup,
        cast(date_day as date) as date_day,
        currency_code as currency_code,

        cast(all_purchases as bigint) as orders,
        cast(first_purchases as bigint) as new_orders,
        cast(all_purchases_units as bigint) as units,
        cast(all_purchases_original_price as double) as gross_sales_local,
        cast(all_purchases_gross_discount as double) as discount_local,
        cast(first_purchases_original_price as double) as new_gross_sales_local,
        cast(first_purchases_gross_discount as double) as new_discount_local,

        cast(direct_clicks as bigint) as direct_clicks,
        cast(branded_search_clicks as bigint) as branded_search_clicks,
        cast(organic_search_clicks as bigint) as organic_search_clicks,
        cast(email_clicks as bigint) as email_clicks,
        cast(referral_clicks as bigint) as referral_clicks,
        cast(all_other_clicks as bigint) as other_clicks
    from source

)

select
    *,
    gross_sales_local - discount_local as net_sales_local,
    new_gross_sales_local - new_discount_local as new_net_sales_local
from typed
