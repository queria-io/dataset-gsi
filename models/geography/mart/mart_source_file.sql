{# 取得したファイルの一覧。1 行が 1 つのファイル #}

SELECT * EXCLUDE (paths)
FROM {{ ref('stg_source_file') }}
ORDER BY url
