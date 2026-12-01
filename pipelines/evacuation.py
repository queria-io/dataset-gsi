"""国土地理院 指定緊急避難場所・指定避難所データのダウンロード。

国土地理院「指定緊急避難場所データ」サイト (hinanmap.gsi.go.jp) から
市区町村提供データを統合した全国版 CSV (UTF-8 BOM 付き) をダウンロードする。

データソース: 指定緊急避難場所データ
https://www.gsi.go.jp/bousaichiri/hinanbasho.html
"""

import logging
from pathlib import Path

from pipelines import source_file
from shared.fetch import fetch_file

logger = logging.getLogger("pipelines")

PAGE_URL = "https://www.gsi.go.jp/bousaichiri/hinanbasho.html"
BASE_URL = "https://hinanmap.gsi.go.jp/hinanjocp/defaultFtpData/csv"

FILES = [
    # 指定避難所（災害対策基本法第49条の7）
    "mergeFromCity_1.csv",
    # 指定緊急避難場所（災害対策基本法第49条の4）
    "mergeFromCity_2.csv",
]


def download_evacuation_data(dest_dir: str) -> None:
    """全国統合版の指定緊急避難場所・指定避難所 CSV をダウンロードする。

    取得したファイルは dest/source_file/evacuation.parquet に記録する。CSV が手元にあり、その記録も
    残っている場合はダウンロードをスキップする。記録が無い CSV は取得し直す。
    """
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    record_path = source_file.path_for(dest, "evacuation")

    urls = {f"{BASE_URL}/{filename}" for filename in FILES}
    # FILES から外れた URL の記録は残さない。残すと同じ paths の行が増え、mart の結合で行が重複する
    recorded = {url: row for url, row in source_file.read(record_path).items() if url in urls}

    for filename in FILES:
        url = f"{BASE_URL}/{filename}"
        csv_path = dest / filename
        if csv_path.exists() and url in recorded:
            logger.info(f"  skip (already exists: {csv_path})")
            recorded[url] = {**recorded[url], "page_url": PAGE_URL, "paths": [str(csv_path)]}
            continue

        # 取得の途中で止まっても、古い記録が新しい CSV に付かないよう先に外しておく
        if recorded.pop(url, None) is not None:
            source_file.write(record_path, list(recorded.values()))

        logger.info(f"  downloading {filename}...")
        source = fetch_file(url, csv_path, user_agent="dataset-gsi")
        recorded[url] = {**source, "page_url": PAGE_URL, "paths": [str(csv_path)]}
        source_file.write(record_path, list(recorded.values()))
        logger.info(f"  {filename} ready in {dest}")

    source_file.write(record_path, list(recorded.values()))
