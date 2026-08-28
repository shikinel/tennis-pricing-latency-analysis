select
    id::integer as market_type_id,
    name::varchar as market_type_name
from {{ ref('market_type') }}