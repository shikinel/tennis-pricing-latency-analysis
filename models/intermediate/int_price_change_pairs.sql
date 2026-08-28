with legacy_changes as (
    select * from {{ ref('int_price_changes') }} where source_id = 1
),

new_changes as (
    select * from {{ ref('int_price_changes') }} where source_id = 2
),


candidate_pairs as (
    select
        legacy.match_id,
        legacy.competition_id,
        legacy.match_start,
        legacy.market_id,
        legacy.market_type_id,
        legacy.selection_type_id,
        legacy.previous_price,
        legacy.new_price,
        legacy.price_changed_at as legacy_platform_changed_at,
        new.price_changed_at as new_platform_changed_at,
        date_diff('microsecond', new.price_changed_at, legacy.price_changed_at) / 1000000.0 as new_platform_advantage_seconds,
        abs(date_diff('microsecond', new.price_changed_at, legacy.price_changed_at)) / 1000000.0 as absolute_latency_seconds

    from legacy_changes legacy

    join new_changes new
        on legacy.match_id = new.match_id
        and legacy.market_id = new.market_id
        and legacy.market_type_id = new.market_type_id
        and legacy.selection_type_id = new.selection_type_id
        and legacy.previous_price = new.previous_price
        and legacy.new_price = new.new_price
        and abs(date_diff('microsecond', new.price_changed_at, legacy.price_changed_at)) <= 5000000
)

select
    *,
    case
        when new_platform_advantage_seconds > 0 then 'new_platform'
        when new_platform_advantage_seconds < 0 then 'legacy_platform'
        else 'same_time'
    end as faster_platform
from candidate_pairs
qualify
    row_number() over (partition by match_id, market_id, market_type_id, selection_type_id, legacy_platform_changed_at
        	       order by absolute_latency_seconds) = 1

    and row_number() over (partition by match_id, market_id, market_type_id, selection_type_id, new_platform_changed_at
        		   order by absolute_latency_seconds) = 1