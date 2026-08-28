select
    match_id,
    market_id,
    market_type_id,
    selection_type_id,
    count(distinct source_id) as platform_count
from {{ ref('int_prices_clean') }}
group by match_id, market_id, market_type_id, selection_type_id
having count(distinct source_id) = 2
