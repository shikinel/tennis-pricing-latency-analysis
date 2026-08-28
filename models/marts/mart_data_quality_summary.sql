{{ config(materialized='table') }}

with price_records_with_reason as (

    select
        pc.*,
        case
            when pc.is_price_null then 'missing_price'
            when pc.is_price_out_of_range then 'out_of_range'
            when pc.is_conflicting_record then 'conflicting_record'
            when pc.duplicate_row_number > 1 then 'duplicate'
            when exists (
                select 1
                from {{ ref('int_heartbeat_invalid_intervals') }} hi
                where hi.source_id = pc.source_id
                  and pc.price_created_at >= hi.invalid_from
                  and pc.price_created_at < hi.invalid_to
            ) then 'heartbeat_outage'
            else 'clean'
        end as record_status
    from {{ ref('int_price_records_classified') }} pc

),

price_summary as (
    select
        count(*) as classified_price_rows,
        count(*) filter (where record_status = 'clean') as clean_price_rows,
        count(*) filter (where record_status <> 'clean') as excluded_price_rows,
        count(*) filter (where record_status = 'missing_price') as missing_price_rows,
        count(*) filter (where record_status = 'out_of_range') as out_of_range_price_rows,
        count(*) filter (where record_status = 'conflicting_record') as conflicting_record_rows,
        count(*) filter (where record_status = 'duplicate') as duplicate_rows_excluded,
        count(*) filter (where record_status = 'heartbeat_outage') as heartbeat_rows_excluded
    from price_records_with_reason

),

heartbeat_summary as (
    select
        count(*) as invalid_heartbeat_intervals,
        coalesce(sum(invalid_duration_seconds), 0) as total_invalid_heartbeat_seconds
    from {{ ref('int_heartbeat_invalid_intervals') }}
),

comparable_series_summary as (
    select count(*) as comparable_selection_series
    from {{ ref('int_comparable_price_series') }}
),

change_summary as (
    select
        count(*) filter (where s.platform_name = 'legacy_platform') as legacy_eligible_changes,
        count(*) filter (where s.platform_name = 'new_platform') as new_eligible_changes
    from {{ ref('int_price_changes') }} c
    join {{ ref('stg_source') }} s
        using (source_id)
),

pair_summary as (
    select count(*) as matched_pairs
    from {{ ref('int_price_change_pairs') }}

),

metrics as (

    select
        10 as metric_order,
        'volume' as metric_group,
        'classified_price_rows' as metric_name,
        cast(classified_price_rows as double) as metric_value,
        'rows' as metric_unit
    from price_summary

    union all

    select
        20,
        'volume',
        'clean_price_rows',
        cast(clean_price_rows as double),
        'rows'
    from price_summary

    union all

    select
        30,
        'volume',
        'excluded_price_rows',
        cast(excluded_price_rows as double),
        'rows'
    from price_summary

    union all

    select
        40,
        'price_quality',
        'clean_price_percentage',
        round(clean_price_rows * 100.0 / nullif(classified_price_rows, 0), 2),
        'percent'
    from price_summary

    union all

    select
        50,
        'price_quality',
        'missing_price_rows',
        cast(missing_price_rows as double),
        'rows'
    from price_summary

    union all

    select
        60,
        'price_quality',
        'out_of_range_price_rows',
        cast(out_of_range_price_rows as double),
        'rows'
    from price_summary

    union all

    select
        70,
        'price_quality',
        'conflicting_record_rows',
        cast(conflicting_record_rows as double),
        'rows'
    from price_summary

    union all

    select
        80,
        'price_quality',
        'duplicate_rows_excluded',
        cast(duplicate_rows_excluded as double),
        'rows'
    from price_summary

    union all

    select
        90,
        'price_quality',
        'heartbeat_rows_excluded',
        cast(heartbeat_rows_excluded as double),
        'rows'
    from price_summary

    union all

    select
        100,
        'heartbeat',
        'invalid_heartbeat_intervals',
        cast(invalid_heartbeat_intervals as double),
        'intervals'
    from heartbeat_summary

    union all

    select
        110,
        'heartbeat',
        'total_invalid_heartbeat_seconds',
        cast(total_invalid_heartbeat_seconds as double),
        'seconds'
    from heartbeat_summary

    union all

    select
        120,
        'comparability',
        'comparable_selection_series',
        cast(comparable_selection_series as double),
        'rows'
    from comparable_series_summary

    union all

    select
        130,
        'matching',
        'legacy_eligible_changes',
        cast(legacy_eligible_changes as double),
        'rows'
    from change_summary

    union all

    select
        140,
        'matching',
        'new_eligible_changes',
        cast(new_eligible_changes as double),
        'rows'
    from change_summary

    union all

    select
        150,
        'matching',
        'matched_pairs',
        cast(matched_pairs as double),
        'rows'
    from pair_summary

    union all

    select
        160,
        'matching',
        'legacy_changes_matched_percentage',
        round(matched_pairs * 100.0 / nullif(legacy_eligible_changes, 0), 2),
        'percent'
    from change_summary
    cross join pair_summary

    union all

    select
        170,
        'matching',
        'new_changes_matched_percentage',
        round(matched_pairs * 100.0 / nullif(new_eligible_changes, 0), 2),
        'percent'
    from change_summary
    cross join pair_summary

    union all

    select
        180,
        'matching',
        'combined_matching_coverage_percentage',
        round(matched_pairs * 2.0 * 100 / nullif(legacy_eligible_changes + new_eligible_changes, 0), 2),
        'percent'
    from change_summary
    cross join pair_summary

)

select *
from metrics