select
    match_id::bigint as match_id,
    competition_id::integer as competition_id,
    match_start::timestamp as match_start,
    source_id::integer as source_id,
    market_id::bigint as market_id,
    market_type_id::integer as market_type_id,
    selection_type_id::integer as selection_type_id,
    created_at::timestamp as price_created_at,
    price::double as price
from {{ ref('price') }}