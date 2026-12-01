"""取得したファイルの記録 (source_file) を Parquet に書く。

1 行が 1 つの取得ファイル。download() が返す行に、掲載ページの URL (page_url) と、
そのファイルから作った手元のファイル (paths) を足して書く。dbt の raw が読み、
各テーブルの行の source_path を paths と突き合わせて source_sha256 を付ける。

記録は取得先のフォルダごとに source_file.parquet に置く。展開済みのファイルが
あって取得をスキップした回も、前回の記録がそのまま残る。同じ URL の行は置き換える。
"""

import json
from pathlib import Path

import duckdb

COLUMNS = {
    "url": "VARCHAR",
    "page_url": "VARCHAR",
    "sha256": "VARCHAR",
    "bytes": "BIGINT",
    "media_type": "VARCHAR",
    "retrieved_at": "VARCHAR",
    "etag": "VARCHAR",
    "last_modified": "VARCHAR",
    "paths": "VARCHAR[]",
}

FILE_NAME = "source_file.parquet"


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    con = duckdb.connect()
    try:
        cursor = con.execute(f"select * from read_parquet('{path}')")
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]
    finally:
        con.close()


def record(dest: Path, rows: list[dict]) -> None:
    """dest/source_file.parquet に rows を書く。前回の記録のうち同じ URL の行は置き換える。"""
    path = dest / FILE_NAME
    merged = {r["url"]: r for r in _read(path)} | {r["url"]: r for r in rows}
    lines = path.with_suffix(".jsonl")
    lines.write_text(
        "".join(json.dumps({c: r.get(c) for c in COLUMNS}, ensure_ascii=False) + "\n" for r in merged.values())
    )
    con = duckdb.connect()
    try:
        con.execute(
            f"copy (select * from read_json('{lines}', format = 'newline_delimited', columns = {COLUMNS}) order by url) "
            f"to '{path}'"
        )
    finally:
        con.close()
        lines.unlink()
