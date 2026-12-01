"""取得したファイルの記録 (source_file) を Parquet に書く。

1 行が 1 つの取得ファイル。fetch_file() などが返す行に、掲載ページの URL (page_url) と、
そのファイルから作った手元のファイル (paths) を足して書く。dbt の raw が data/source_file/*.parquet を読み、
各テーブルの行の source_path を paths と突き合わせて source_sha256 を付ける。

記録は取得の処理ごとに data/source_file/<名前>.parquet に置く。write は渡した行でそのファイルを丸ごと置き換える。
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

DIR_NAME = "source_file"


def path_for(dest: Path, name: str) -> Path:
    return dest / DIR_NAME / f"{name}.parquet"


def _quote(path: Path) -> str:
    return "'" + str(path).replace("'", "''") + "'"


def read(path: Path) -> dict[str, dict]:
    """path の行を URL ごとに返す。記録が無ければ空。"""
    if not path.exists():
        return {}
    con = duckdb.connect()
    try:
        cursor = con.execute(f"select * from read_parquet({_quote(path)})")
        names = [d[0] for d in cursor.description]
        return {row["url"]: row for row in (dict(zip(names, values)) for values in cursor.fetchall())}
    finally:
        con.close()


def write(path: Path, rows: list[dict]) -> None:
    """path を rows で置き換える。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = path.with_suffix(".jsonl")
    lines.write_text(
        "".join(json.dumps({c: r.get(c) for c in COLUMNS}, ensure_ascii=False) + "\n" for r in rows)
    )
    con = duckdb.connect()
    try:
        con.execute(
            f"copy (select * from read_json({_quote(lines)}, format = 'newline_delimited', columns = {COLUMNS}) "
            f"order by url) to {_quote(path)}"
        )
    finally:
        con.close()
        lines.unlink()
