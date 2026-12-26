-- After removing duplicate accounts, no two remaining brands may still show the same country orders.
select overlap.*
from {{ ref('int_brand_overlap') }} as overlap
inner join {{ ref('dim_brand') }} as mine on overlap.brand_id = mine.brand_key
inner join {{ ref('dim_brand') }} as other on overlap.other_brand_id = other.brand_key
