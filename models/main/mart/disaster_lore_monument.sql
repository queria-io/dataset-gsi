{{ config(materialized='table') }}

-- 自然災害伝承碑の位置（ポイント）
SELECT
    monument_id,
    municipality_code,
    monument_name,
    erected_year_label,
    erected_year,
    address,
    disaster_name,
    disaster_type,
    is_flood,
    is_landslide,
    is_storm_surge,
    is_earthquake,
    is_tsunami,
    is_volcano,
    is_other,
    lore,
    latitude,
    longitude,
    ST_Point(longitude, latitude) AS geometry,
    published_date,
    last_revised_date,
    restriction,
    sf.sha256 AS source_sha256
FROM {{ ref('stg_disaster_lore_monument') }} AS t
LEFT JOIN {{ ref('stg_source_file') }} AS sf ON list_contains(sf.paths, t.source_path)
