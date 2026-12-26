-- Every defect found in the source, how often it occurs and what was done about it.
-- The counts are computed, so this table changes when the data does.
with brand_day as (

    select * from {{ ref('stg_conjura__brand_day') }}

),

cells as (

    select
        sum(n_missing_cells) as n_missing,
        sum(case when spend_status in ('never_used', 'outside_active') then n_missing_cells else 0 end)
            as n_explained,
        sum(n_clicks_without_spend) as n_clicks_without_spend,
        sum(n_spend_without_clicks) as n_spend_without_clicks
    from {{ ref('mart_null_spend_audit') }}

),

issues as (

    select
        1 as issue_sort,
        'Country rows repeat the brand total' as issue,
        count(*) as n_affected,
        'daily rows' as unit,
        'Kept in a separate fact table and never added to the total' as treatment,
        'assert_country_rows_never_exceed_rollup' as guarded_by
    from brand_day
    where not is_rollup

    union all

    select
        2,
        'One company reports through several accounts',
        count(*),
        'brand ids',
        'Kept the account that covers most countries',
        'assert_no_duplicate_businesses_in_dim_brand'
    from {{ ref('int_brand_profile') }}
    where is_duplicate

    union all

    select
        3,
        'Spend is empty, the channel was not in use',
        n_explained,
        'daily cells',
        'Read as zero: never used, or outside the first and last spend day',
        'classifies_every_empty_spend_cell'
    from cells

    union all

    select
        4,
        'Spend is empty between two active days',
        n_missing - n_explained,
        'daily cells',
        'Read as a pause and compared with clicks',
        'classifies_every_empty_spend_cell'
    from cells

    union all

    select
        5,
        'Clicks but no spend: a lost cost record',
        n_clicks_without_spend,
        'daily cells',
        'Left as delivered. The build fails if the number grows',
        'assert_tracking_gaps_do_not_grow'
    from cells

    union all

    select
        6,
        'Spend but no clicks: a lost click record',
        n_spend_without_clicks,
        'daily cells',
        'Spend is used, clicks are not part of the model',
        'assert_spend_reconciles_raw_to_fact'
    from cells

)

select
    cast(issue_sort as integer) as issue_sort,
    issue,
    cast(n_affected as bigint) as n_affected,
    unit,
    treatment,
    guarded_by
from issues
