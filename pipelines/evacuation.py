"""国土地理院 指定緊急避難場所・指定避難所データのダウンロード。

国土地理院「指定緊急避難場所データ」サイト (hinanmap.gsi.go.jp) から
市区町村提供データを統合した全国版 CSV (UTF-8 BOM 付き) をダウンロードする。

データソース: 指定緊急避難場所データ
https://www.gsi.go.jp/bousaichiri/hinanbasho.html
"""

import logging
from pathlib import Path

from pipelines.source_file import record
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

    取得したファイルは dest/source_file.parquet に記録する。既にダウンロード済みの場合はスキップする。
    """
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)

    for filename in FILES:
        csv_path = dest / filename
        if csv_path.exists():
            logger.info(f"  skip (already exists: {csv_path})")
            continue

        logger.info(f"  downloading {filename}...")
        source = fetch_file(f"{BASE_URL}/{filename}", csv_path, user_agent="dataset-gsi")
        record(dest, [{**source, "page_url": PAGE_URL, "paths": [str(csv_path)]}])
        logger.info(f"  {filename} ready in {dest}")
