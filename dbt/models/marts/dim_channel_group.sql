-- Kept apart from dim_channel because model results exist per group, not per channel. Facts carry
-- both keys, so the model stays a star instead of chaining channel to group.
select
    channel_group_key,
    channel_group_name,
    demand_role,
    is_optimised,
    cast(sort_order as integer) as channel_group_sort,
    grouping_reason
from {{ ref('seed_channel_groups') }}
