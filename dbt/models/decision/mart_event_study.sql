-- Average path of net sales around a switch, shown as if every switch were a switch-off.
select
    cast(week_from_switch as integer) as week_from_switch,
    sales_change,
    change_low,
    change_high,
    cast(n_switches as integer) as n_switches
from {{ source('model_output', 'event_study') }}
order by week_from_switch
