select
    id::integer as competition_id,
    name::varchar as competition_name
from {{ ref('competition') }}