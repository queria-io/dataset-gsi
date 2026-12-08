{# 最適化ベクトルタイルの地物。pipelines/base_map.py がズームレベル 16 のタイル 2,000 枚ごとに書いた Parquet をそのまま読む
   （1 行が 1 つの地物の 1 タイル分、形は WKB、属性はタイルの名前と値のまま）。 #}

select * from read_parquet('data/base_map/feature/part-*.parquet')
