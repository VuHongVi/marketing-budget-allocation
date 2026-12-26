-- The caps the plan was solved for. Integer percent as key: a float key would not join reliably.
select distinct
    cast(round(shift_cap * 100) as integer) as shift_cap_key,
    'up to ' || cast(cast(round(shift_cap * 100) as integer) as varchar) || '%' as shift_cap_label
from {{ source('model_output', 'portfolio_gain') }}
order by shift_cap_key
