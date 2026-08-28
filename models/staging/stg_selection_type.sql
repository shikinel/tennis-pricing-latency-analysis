select
    id::integer as selection_type_id,
    name::varchar as selection_type_name
from {{ ref('selection_type') }}