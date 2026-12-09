{# 取得したファイルの記録 (data/source_file/*.parquet、pipelines/source_file.py が取得の処理ごとに書く)。取得したままの形 #}

SELECT * FROM read_parquet('data/source_file/*.parquet')
