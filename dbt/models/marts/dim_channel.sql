select
    channel_key,
    channel_name,
    platform,
    channel_group_key,
    cast(sort_order as integer) as channel_sort
from {{ ref('seed_channels') }}
