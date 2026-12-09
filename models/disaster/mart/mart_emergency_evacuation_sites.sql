{{ config(materialized='table') }}

-- 指定緊急避難場所の位置（ポイント）
SELECT
    site_id,
    prefecture_and_city,
    site_name,
    address,
    for_flood,
    for_landslide,
    for_storm_surge,
    for_earthquake,
    for_tsunami,
    for_large_fire,
    for_inland_flooding,
    for_volcano,
    same_address_as_shelter,
    latitude,
    longitude,
    ST_Point(longitude, latitude) AS geometry,
    note,
    sf.sha256 AS source_sha256
FROM {{ ref('stg_emergency_evacuation_site') }} AS t
LEFT JOIN {{ ref('stg_source_file') }} AS sf ON list_contains(sf.paths, t.source_path)
