-- Error on the last 8 weeks of every business, which no model had seen. Grain: candidate model.
select
    candidate as model_key,
    case candidate
        when 'naive' then 'Same as the last 8 weeks'
        when 'seasonal' then 'Plus season'
        when 'pooled' then 'Plus spend, same effect for every business'
        when 'partially_pooled' then 'Plus differences between businesses'
    end as model_name,
    cast(case candidate when 'naive' then 1 when 'seasonal' then 2 when 'pooled' then 3 else 4 end as integer)
        as model_sort,
    median_ape,
    mean_ape,
    share_brands_better_than_naive
from {{ source('model_output', 'holdout_summary') }}
order by model_sort
