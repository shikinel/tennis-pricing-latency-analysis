select
    match_id::bigint as match_id,
    event_phase::varchar as event_phase,
    created_at::timestamp as event_state_created_at
from {{ ref('event_states') }}