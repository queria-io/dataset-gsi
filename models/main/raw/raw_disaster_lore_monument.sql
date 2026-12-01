{# 国土地理院 自然災害伝承碑データ（全国 CSV、UTF-8 BOM 付き）
   https://www.gsi.go.jp/bousaichiri/denshouhi_datainfo.html #}

{{ config(materialized='table') }}

-- source_path は読んだファイルのパス。source_file の paths と突き合わせる
select * exclude (filename), filename as source_path
from read_csv(
    'data/disaster_lore.csv',
    header=true,
    filename=true,
    columns={
        'monument_id': 'VARCHAR',
        'monument_name': 'VARCHAR',
        'erected_year': 'VARCHAR',
        'address': 'VARCHAR',
        'disaster_name': 'VARCHAR',
        'disaster_type': 'VARCHAR',
        'lore': 'VARCHAR',
        'latitude': 'VARCHAR',
        'longitude': 'VARCHAR',
        'published_date': 'VARCHAR',
        'revised_dates': 'VARCHAR',
        'restriction': 'VARCHAR'
    }
)
