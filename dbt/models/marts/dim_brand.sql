-- One row per real business: 90 of the 93 brand ids in the source. Every fact joins this table, so
-- the three duplicate accounts never reach a total.
--
-- The source id is already an anonymised hash, so it serves as the durable key. With 90 distinct
-- values, a columnar engine dictionary-encodes it to the size of a small integer.
with businesses as (

    select
        *,
        case
            when vertical is null then 'Unclassified'
            when count(*) over (partition by vertical) >= 5 then vertical
            else 'Other verticals'
        end as vertical_group
    from {{ ref('int_brand_profile') }}
    where not is_duplicate

)

select
    brand_id as brand_key,
    vertical_group || ' ' || lpad(
        cast(row_number() over (partition by vertical_group order by first_date, brand_id) as varchar), 2, '0'
    ) as brand_label,
    vertical_group,
    coalesce(vertical, 'Unclassified') as vertical,
    coalesce(subvertical, 'Unclassified') as subvertical,
    primary_territory,
    currency_code,
    first_date,
    last_date,
    n_days,
    n_countries_reported,
    case
        when net_sales_usd_last_52w < 1e6 then 'Under $1M'
        when net_sales_usd_last_52w < 5e6 then '$1M to $5M'
        when net_sales_usd_last_52w < 20e6 then '$5M to $20M'
        else 'Over $20M'
    end as size_band,
    case
        when net_sales_usd_last_52w < 1e6 then 1
        when net_sales_usd_last_52w < 5e6 then 2
        when net_sales_usd_last_52w < 20e6 then 3
        else 4
    end as size_band_sort,
    net_sales_usd_last_52w
from businesses
