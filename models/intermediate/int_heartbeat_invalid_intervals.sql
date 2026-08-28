{{ config(materialized='table') }}

with ordered as (
    select
        source_id,
        heartbeat_created_at,
        lag(heartbeat_created_at) over (partition by source_id order by heartbeat_created_at) as previous_heartbeat_at
    from {{ ref('stg_heartbeat') }}
)

select
    h.source_id,
    s.platform_name,
    previous_heartbeat_at + interval '2 seconds' as invalid_from,
    heartbeat_created_at as invalid_to,
    date_diff('microsecond', previous_heartbeat_at, heartbeat_created_at) / 1000000.0 - 2 as invalid_duration_seconds
from ordered h
join {{ ref('stg_source') }} s using (source_id)
where previous_heartbeat_at is not null
  and heartbeat_created_at - previous_heartbeat_at > interval '2 seconds'
