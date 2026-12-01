{{ config(materialized='table') }}

-- 日本の主な山岳の山頂の位置と標高（ポイント）
SELECT
    mountain_id,
    index_number,
    mountain_index,
    mountain_name,
    peak_name,
    mountain_name_kana,
    peak_name_kana,
    elevation_m,
    point_type,
    prefectures,
    prefecture_names,
    latitude,
    longitude,
    ST_Point(longitude, latitude) AS geometry,
    sf.sha256 AS source_sha256
FROM {{ ref('stg_mountain') }} AS t
LEFT JOIN {{ ref('stg_source_file') }} AS sf ON list_contains(sf.paths, t.source_path)
