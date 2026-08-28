-- A matching pair must respect the analytical window used by the project.
select *
from {{ ref('int_price_change_pairs') }}
where absolute_latency_seconds > 5
