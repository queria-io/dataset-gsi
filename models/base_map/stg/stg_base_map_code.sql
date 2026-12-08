{# コード一覧に型を付ける。 #}

select layer, cast(code as integer) as code, name, part
from {{ ref('raw_base_map_code') }}
