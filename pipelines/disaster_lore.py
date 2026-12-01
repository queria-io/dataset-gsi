"""国土地理院 自然災害伝承碑データのダウンロード。

全国分を1ファイルにまとめた CSV（UTF-8 BOM 付き）が ZIP で配布されている。
ZIP のファイル名は版ごとに変わるので、ダウンロードページのリンクから URL を取る。

データソース: 自然災害伝承碑
https://www.gsi.go.jp/bousaichiri/denshouhi_datainfo.html
"""

import io
import logging
import re
import zipfile
from pathlib import Path
from urllib.parse import urljoin

from pipelines import source_file
from pipelines.fetch import fetch, fetch_source
from shared.fetch import write_atomic

logger = logging.getLogger("pipelines")

PAGE_URL = "https://www.gsi.go.jp/bousaichiri/denshouhi_download.html"

OUTPUT = "disaster_lore.csv"

LINK_RE = re.compile(r'<a href="([^"]+\.zip)">\s*自然災害伝承碑データ（CSV形式）')


def download_disaster_lore_data(dest_dir: str) -> None:
    """自然災害伝承碑の全国 CSV を取得して disaster_lore.csv に置く。

    取得した ZIP は dest/source_file/disaster_lore.parquet に記録する。
    CSV とその記録の両方が手元にある場合はスキップする。
    """
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    out_path = dest / OUTPUT
    record_path = source_file.path_for(dest, "disaster_lore")
    if out_path.exists() and record_path.exists():
        logger.info(f"  skip (already exists: {out_path})")
        return
    # 取得の途中で止まっても、古い記録が新しい CSV に付かないよう先に消しておく
    record_path.unlink(missing_ok=True)

    page = fetch(PAGE_URL).decode("utf-8")
    m = LINK_RE.search(page)
    if not m:
        raise RuntimeError(f"CSV の ZIP へのリンクが見つからない: {PAGE_URL}")
    zip_url = urljoin(PAGE_URL, m.group(1))

    logger.info(f"  downloading {zip_url}...")
    zip_data, source = fetch_source(zip_url, PAGE_URL)
    with zipfile.ZipFile(io.BytesIO(zip_data)) as zf:
        csv_names = [n for n in zf.namelist() if n.endswith(".csv")]
        if len(csv_names) != 1:
            raise RuntimeError(f"ZIP 内の CSV が1つではない: {csv_names}")
        data = zf.read(csv_names[0])

    write_atomic(out_path, data)
    source_file.write(record_path, [{**source, "paths": [str(out_path)]}])
    logger.info(f"  {OUTPUT} ready in {dest} ({csv_names[0]})")
