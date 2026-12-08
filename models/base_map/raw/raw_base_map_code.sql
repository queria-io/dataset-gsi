{# 注記分類コード・地物種別コード一覧。pipelines/base_map.py が Excel から取ったものをそのまま読む。 #}

select * from read_parquet('data/base_map/code.parquet')
