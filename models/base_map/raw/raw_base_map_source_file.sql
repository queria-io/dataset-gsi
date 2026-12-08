{# 最適化ベクトルタイルとコード一覧を取得した記録（pipelines/base_map.py が書く）。取得したままの形 #}

select * from read_parquet('data/base_map/source_file.parquet')
