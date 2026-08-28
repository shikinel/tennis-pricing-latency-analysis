select
    source_id::integer as source_id,
    time_created::bigint as time_created_microseconds,
    make_timestamp(time_created::bigint) as heartbeat_created_at,
    value::varchar as heartbeat_value
from {{ ref('heartbeat') }}