{{ config(materialized='table') }}

with classified as (
    select
        p.*,
        count(distinct price) over (
            partition by source_id, match_id, market_id, market_type_id,
                selection_type_id, price_created_at)
        +
        max((price is null)::integer) over (
            partition by source_id, match_id, market_id, market_type_id,
                selection_type_id, price_created_at) as distinct_price_count,
        row_number() over (
            partition by source_id, match_id, market_id, market_type_id,
                selection_type_id, price_created_at, price) as duplicate_row_number
    from {{ ref('stg_price') }} p
)
select
    *,
    price is null as is_price_null,
    coalesce(price <= 0 or price >= 1, false) as is_price_out_of_range,
    distinct_price_count > 1 as is_conflicting_record
from classified