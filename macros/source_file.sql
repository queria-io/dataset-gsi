{# 取得したファイルの記録を型付けする。paths はそのファイルから作った手元のファイルで、各テーブルの行の source_path と突き合わせる #}
{% macro source_file_stg(raw) %}
SELECT
    url,
    page_url,
    sha256,
    bytes,
    media_type,
    CAST(retrieved_at AS TIMESTAMPTZ) AS retrieved_at,
    etag,
    last_modified,
    paths
FROM {{ ref(raw) }}
{% endmacro %}
