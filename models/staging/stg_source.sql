select
    id::integer as source_id,
    name::varchar as platform_name
from {{ ref('source') }}