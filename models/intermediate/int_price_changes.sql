with sequenced as (
    select
        p.*,

        lag(price) over (partition by source_id, match_id, market_id, market_type_id, selection_type_id
            order by price_created_at) as previous_price

    from {{ ref('int_prices_clean') }} p

    join {{ ref('int_comparable_price_series') }}
        using (match_id, market_id, market_type_id, selection_type_id)
)

select
    source_id, match_id, competition_id,
    match_start, market_id, market_type_id,
    selection_type_id, previous_price,
    price as new_price, price_created_at as price_changed_at
from sequenced
where previous_price is not null
  and price <> previous_price