select
    strategy_key,
    strategy_name,
    cast(strategy_sort as integer) as strategy_sort,
    what_it_does
from {{ ref('seed_strategies') }}
