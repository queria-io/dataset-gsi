{{ config(materialized='table') }}

-- 指定避難所の位置（ポイント）
SELECT
    site_id,
    prefecture_and_city,
    site_name,
    address,
    same_address_as_evacuation_site,
    additional_matters,
    accepted_evacuees,
    latitude,
    longitude,
    ST_Point(longitude, latitude) AS geometry,
    note,
    sf.sha256 AS source_sha256
FROM {{ ref('stg_designated_shelter') }} AS t
LEFT JOIN {{ ref('stg_source_file') }} AS sf ON list_contains(sf.paths, t.source_path)
