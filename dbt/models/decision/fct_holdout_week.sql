-- Forecast against reality. Grain: business x holdout week. Values are sales relative to the mean of
-- the 8 weeks before the holdout: 1.10 means 10% higher.
select
    brand_key,
    cast(week_start_date as date) as week_start_date,
    exp(actual) as actual_index,
    exp(partially_pooled) as predicted_index,
    abs(exp(partially_pooled - actual) - 1) as absolute_percentage_error,
    abs(exp(naive - actual) - 1) as naive_percentage_error
from {{ source('model_output', 'holdout_weekly') }}
order by brand_key, week_start_date
