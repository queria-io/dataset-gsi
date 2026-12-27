# 運用メモ

## ビルド

```bash
uv sync
bash scripts/build.sh
```

パイプラインは避難場所の全国統合 CSV（UTF-8 BOM 付き）を `data/` にダウンロードし（既存ファイルはスキップ）、dbt で raw → stg → mart の3層を構築する。面積調は毎回配布ページから最新と過去の CSV（UTF-8 または CP932）を取得し、縦持ちの `data/municipality_area.csv` にまとめる。自然災害伝承碑はダウンロードページから最新の ZIP を探し、中の CSV を `data/disaster_lore.csv` に置く。日本の主な山岳標高はダウンロードページから最新の CSV（Shift_JIS）を探し、UTF-8 にして `data/mountain.csv` に置く。

## 地図の地物（base_map）

最適化ベクトルタイルの PMTiles は全国で約 17GB あり、GitHub のランナーのディスクに収まらないので、Sync では作らない（`SYNC_MODE` が空なら main（disaster と geography のスキーマ）だけ）。手元で `SYNC_MODE=base_map bash scripts/build.sh` を流す。作らなかったスキーマのテーブルは公開中のバージョンのまま残る。

- PMTiles を `data/base_map/raw/` に取り、ズームレベル 16 のタイル（約 216 万枚）を 500 枚ずつ並列に読んで `data/base_map/feature/part-NNNNN.parquet` に書く。変換を終えたら PMTiles は消す
- 途中で止まったら、もう一度流すと同じ PMTiles なら取り直さず、書き終えた Parquet の続きから変換する
- 前回の取得と ETag が同じで変換済みなら、取得も変換もしない
- 並列の数は `BASE_MAP_WORKERS`（既定は CPU の半分、最大 8）。1 タイル 30ms 前後。塊は 500 タイルで、都市部の塊は 1 プロセスで数 GB 使う。塊の大きさを変えたら `data/base_map/feature/` を消してから流す
- dbt の段階は数億行を並べ替えるので、DuckDB のメモリの上限を `DUCKDB_MEMORY_LIMIT=24GB` のように絞って流す（既定は 80%）。ほかの重いビルドと同時に流さない
- 全国を取らずに試すときは `BASE_MAP_BBOX=136.89,35.53,136.93,35.56`（経度,緯度,経度,緯度）で、その範囲のタイルだけを部分取得する。このとき source_file の sha256 は空になる
- 知らないレイヤー・属性がタイルにあると止まる。配布元が試験公開で、属性が変わることがある。`pipelines/base_map.py` の `LAYERS` と stg・mart を直す
