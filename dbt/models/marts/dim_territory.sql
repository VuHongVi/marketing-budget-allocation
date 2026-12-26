select territory_name as territory_key, territory_name, iso_code, region
from {{ ref('seed_territories') }}
where territory_name <> 'All Territories'
