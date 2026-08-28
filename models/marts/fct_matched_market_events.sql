with paired_changes as (

    select
        p.*,
        c.competition_name,
        mt.market_type_name
    from {{ ref('int_price_change_pairs') }} p
    left join {{ ref('stg_competition') }} c
        using (competition_id)
    left join {{ ref('stg_market_type') }} mt
        using (market_type_id)

),

market_events as (

    select
        match_id,
        competition_id,
        competition_name,
        match_start,
        market_id,
        market_type_id,
        market_type_name,
        legacy_platform_changed_at,
        new_platform_changed_at,
        new_platform_advantage_seconds,
        absolute_latency_seconds,
        faster_platform,
        count(*) as selection_rows_in_event

    from paired_changes

    group by
        match_id,
        competition_id,
        competition_name,
        match_start,
        market_id,
        market_type_id,
        market_type_name,
        legacy_platform_changed_at,
        new_platform_changed_at,
        new_platform_advantage_seconds,
        absolute_latency_seconds,
        faster_platform

)

select
    md5(
        concat_ws('|',
            match_id::varchar,
            market_id::varchar,
            legacy_platform_changed_at::varchar,
            new_platform_changed_at::varchar
        )
    ) as market_event_id,

    *

from market_events