{# 最適化ベクトルタイルの 1 つのレイヤーのテーブル。1 行が 1 つの地物の、ズームレベル 16 のタイル 1 枚の中の部分。
   地物種別コードの名前をコード一覧から付け、PMTiles の sha256 を source_sha256 にする。
   tile_id（PMTiles のタイルの番号、ヒルベルト曲線の順）で並べるので、近い地物が同じ行グループに入る。 #}
{% macro base_map_layer(layer, columns=[]) %}
with pmtiles as (
    select sha256 from {{ ref('stg_base_map_source_file') }} where url like '%.pmtiles'
)

select
    f.tile_x,
    f.tile_y,
    f.feature_index,
    f.code,
    c.name as type,
    c.part as subtype,
    {%- for column in columns %}
    f.{{ column }},
    {%- endfor %}
    f.geometry,
    pmtiles.sha256 as source_sha256
from {{ ref('stg_base_map_feature') }} f
left join {{ ref('stg_base_map_code') }} c on c.layer = f.layer and c.code = f.code
cross join pmtiles
where f.layer = '{{ layer }}'
order by f.tile_id, f.feature_index
{% endmacro %}
