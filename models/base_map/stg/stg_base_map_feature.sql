{# 地物の属性を英語の列名にして型を付け、形を GEOMETRY にする。数の属性はタイルでは浮動小数のことがあるので、整数のものは整数にする。
   vt_arrng はタイルの中で値が無いときに -2147483648 が入っているので NULL にする。 #}

select
    layer,
    tile_id,
    tile_x,
    tile_y,
    feature_index,
    cast(vt_code as integer) as code,
    vt_text as text,
    cast(nullif(vt_arrng, -2147483648) as integer) as arrangement,
    coalesce(vt_arrngagl, vt_angle) as angle,
    cast(vt_flag17 as integer) as flag17,
    cast(vt_lvorder as integer) as level,
    cast(vt_drworder as integer) as draw_order,
    vt_alti as elevation_m,
    vt_depth as depth_m,
    vt_railstate as rail_state,
    vt_rtcode as operator_type,
    vt_sngldbl as tracks,
    vt_rdctg as road_class,
    vt_rnkwidth as width_class,
    cast(vt_width as integer) as display_width,
    vt_tollsect as toll,
    cast(vt_motorway as integer) as motorway,
    st_geomfromwkb(geometry) as geometry
from {{ ref('raw_base_map_feature') }}
