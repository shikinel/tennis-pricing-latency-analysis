{{ config(materialized='table') }}

select pc.* exclude (
    distinct_price_count,
    duplicate_row_number,
    is_price_null,
    is_price_out_of_range,
    is_conflicting_record
)
from {{ ref('int_price_records_classified') }} pc
where not is_price_null
  and not is_price_out_of_range
  and not is_conflicting_record
  and duplicate_row_number = 1
  and not exists (
      select 1
      from {{ ref('int_heartbeat_invalid_intervals') }} hi
      where hi.source_id = pc.source_id
        and pc.price_created_at >= hi.invalid_from
        and pc.price_created_at < hi.invalid_to
  )
