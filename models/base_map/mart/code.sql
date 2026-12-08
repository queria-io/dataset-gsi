{# 地物種別コード・注記分類コードの名前。1 行が 1 つのレイヤーの 1 つのコード #}

select * from {{ ref('stg_base_map_code') }}
order by layer, code
