"""国土地理院 データパイプライン。

スキーマごとに取得して dbt build する。作るスキーマは SYNC_MODE（カンマ区切り）で選び、
空なら main だけを作る。選ばなかったスキーマのテーブルは、公開中のバージョンのまま残る
（shared/scripts/build-fdl.sh は公開中のカタログを clone してから作る）。

- main: disaster（指定緊急避難場所・指定避難所・自然災害伝承碑）と geography（面積調・山岳標高）のスキーマ（どれも小さい CSV）
- base_map: 最適化ベクトルタイル（PMTiles は全国で約 17GB。GitHub のランナーのディスクに収まらないので、手元で作る）

例: SYNC_MODE=base_map scripts/build.sh
"""

import logging
import os

from dbt.cli.main import dbtRunner

from pipelines.area import download_area_data
from pipelines.base_map import download_base_map
from pipelines.disaster_lore import download_disaster_lore_data
from pipelines.evacuation import download_evacuation_data
from pipelines.mountain import download_mountain_data

# dbt を読み込むとルートロガーが先に設定されるので、force で上書きする
logging.basicConfig(level=logging.INFO, format="%(message)s", force=True)
logger = logging.getLogger("pipelines")


def download_main() -> None:
    logger.info("evacuation (指定緊急避難場所・指定避難所)")
    download_evacuation_data("data")
    logger.info("area (全国都道府県市区町村別面積調)")
    download_area_data("data")
    logger.info("disaster_lore (自然災害伝承碑)")
    download_disaster_lore_data("data")
    logger.info("mountain (日本の主な山岳標高)")
    download_mountain_data("data")


DOWNLOADS = {
    "main": download_main,
    "base_map": download_base_map,
}

# SYNC_MODE の名前ごとに dbt で作るスキーマ（models/ のフォルダ名）
SCHEMAS = {
    "main": ["disaster", "geography"],
    "base_map": ["base_map"],
}


def schemas() -> list[str]:
    names = [s.strip() for s in os.environ.get("SYNC_MODE", "").split(",") if s.strip()] or ["main"]
    unknown = sorted(set(names) - DOWNLOADS.keys())
    if unknown:
        raise SystemExit(f"SYNC_MODE に知らないスキーマがある: {', '.join(unknown)}")
    return names


def dbt_build(names: list[str]) -> None:
    dbt = dbtRunner()
    # models/<スキーマ>/ のフォルダで選ぶ
    select = ["--select", *(f"path:models/{schema}" for name in names for schema in SCHEMAS[name])]
    for command in (["deps"], ["build", *select], ["docs", "generate"]):
        if not dbt.invoke(command).success:
            raise SystemExit(f"dbt {' '.join(command)} failed")


def main():
    names = schemas()
    for name in names:
        logger.info("download: %s", name)
        DOWNLOADS[name]()
    logger.info("dbt build: %s", ", ".join(names))
    dbt_build(names)


if __name__ == "__main__":
    main()
