"""国土地理院最適化ベクトルタイルの取り込み。

全国 1 ファイルの PMTiles（約 17GB）で配布されている。最も詳しいズームレベル 16 のタイルを全部読み、
地物をタイルの範囲で切って経緯度にし、1 行が 1 つの地物の 1 タイル分の Parquet にする。
地物の種類の名前は「注記分類コード・地物種別コード一覧」（Excel）から取る。

1. PMTiles を data/base_map/raw/ に取得する（前回と ETag が同じで、変換済みなら取り直さない）
2. ズームレベル 16 のタイルを 500 枚ずつ並列に読み、data/base_map/feature/part-NNNNN.parquet に書く
3. 地物種別コードの一覧を data/base_map/code.parquet に書く
4. 取得の記録を data/base_map/source_file.parquet に書く

BASE_MAP_BBOX（経度,緯度,経度,緯度）を渡すと、その範囲のタイルだけを PMTiles から部分取得して読む。
全国を取らずにビルドを確かめるときに使う。

データソース: 国土地理院最適化ベクトルタイル
https://github.com/gsi-cyberjapan/optimal_bvmap
"""

import gzip
import hashlib
import json
import logging
import math
import os
import shutil
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import mapbox_vector_tile
import numpy as np
import openpyxl
import pyarrow as pa
import pyarrow.parquet as pq
import shapely
from pmtiles.tile import deserialize_directory, deserialize_header, tileid_to_zxy
from shapely.geometry import shape

from pipelines import source_file
from pipelines.fetch import SSL_CONTEXT, USER_AGENT, fetch_source

logger = logging.getLogger("pipelines")

PAGE_URL = "https://github.com/gsi-cyberjapan/optimal_bvmap"
PMTILES_URL = "https://cyberjapandata.gsi.go.jp/xyz/optimal_bvmap-v1/optimal_bvmap-v1.pmtiles"
CODES_URL = "https://maps.gsi.go.jp/help/pdf/vector/optbv_featurecodes.xlsx"
ZOOM = 16
# 都市部のタイルは 1 枚に数千の地物がある。1 塊の行を Python のリストに持つので、塊を小さくしてメモリを抑える
CHUNK = 500
OUT = Path("data/base_map")

# レイヤーごとの属性（地物種別コード vt_code 以外）。知らないレイヤー・属性が来たら止める
LAYERS = {
    "AdmArea": [],
    "AdmBdry": [],
    "Anno": ["vt_text", "vt_arrng", "vt_arrngagl", "vt_dsppos", "vt_flag17"],
    "BldA": ["vt_lvorder"],
    "Cntr": ["vt_alti"],
    "Cstline": [],
    "Isbt": ["vt_depth"],
    "PwrTrnsmL": [],
    "RailCL": ["vt_flag17", "vt_lvorder", "vt_railstate", "vt_rtcode", "vt_sngldbl"],
    "RailTrCL": ["vt_drworder"],
    "RdCL": [
        "vt_drworder",
        "vt_flag17",
        "vt_lvorder",
        "vt_motorway",
        "vt_rdctg",
        "vt_rnkwidth",
        "vt_tollsect",
        "vt_width",
    ],
    "RdCompt": [],
    "RdEdg": ["vt_drworder"],
    "RvrCL": [],
    "SpcfArea": [],
    "StrctArea": [],
    "StrctLine": [],
    "TpgphArea": ["vt_flag17"],
    "TpgphLine": [],
    "WA": [],
    "WL": [],
    "WRltLine": ["vt_angle"],
    "WStrA": [],
    "WStrL": ["vt_flag17"],
}
TEXT = {"vt_text", "vt_dsppos", "vt_railstate", "vt_rtcode", "vt_sngldbl", "vt_rdctg", "vt_rnkwidth", "vt_tollsect"}
ATTRIBUTES = sorted({"vt_code", *(a for attrs in LAYERS.values() for a in attrs)})
SCHEMA = pa.schema(
    [
        ("layer", pa.string()),
        ("tile_id", pa.uint64()),
        ("tile_x", pa.int32()),
        ("tile_y", pa.int32()),
        ("feature_index", pa.int32()),
        *((a, pa.string() if a in TEXT else pa.float64()) for a in ATTRIBUTES),
        ("geometry", pa.binary()),
    ]
)


# --- PMTiles の読み出し（手元のファイルか、URL への範囲指定の取得） ---


def read_range(source: str, offset: int, length: int) -> bytes:
    if source.startswith("https://"):
        req = Request(source, headers={"User-Agent": USER_AGENT, "Range": f"bytes={offset}-{offset + length - 1}"})
        with urlopen(req, context=SSL_CONTEXT, timeout=120) as resp:
            return resp.read()
    with open(source, "rb") as f:
        f.seek(offset)
        return f.read(length)


def zoom_tiles(source: str, bbox: tuple[float, float, float, float] | None) -> list[tuple[int, int, int]]:
    """ズームレベル 16 のタイルの (tile_id, offset, length) を tile_id の順に返す。"""
    header = deserialize_header(read_range(source, 0, 127))
    data_offset = header["tile_data_offset"]
    if bbox:
        n = 2**ZOOM
        x0, y1 = lonlat_to_tile(bbox[0], bbox[1], n)
        x1, y0 = lonlat_to_tile(bbox[2], bbox[3], n)
    tiles = []

    def walk(offset: int, length: int) -> None:
        for e in deserialize_directory(read_range(source, offset, length)):
            if e.run_length == 0:
                walk(header["leaf_directory_offset"] + e.offset, e.length)
                continue
            # 同じ中身のタイル（海など）は run_length で続く tile_id をまとめている
            for tile_id in range(e.tile_id, e.tile_id + e.run_length):
                z, x, y = tileid_to_zxy(tile_id)
                if z == ZOOM and (not bbox or (x0 <= x <= x1 and y0 <= y <= y1)):
                    tiles.append((tile_id, data_offset + e.offset, e.length))

    walk(header["root_offset"], header["root_length"])
    return sorted(tiles)


def lonlat_to_tile(lon: float, lat: float, n: int) -> tuple[int, int]:
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return x, y


# --- タイルを行にする ---


def to_lonlat(x: int, y: int, extent: int):
    """タイル内の座標（左上が原点）を経緯度にする関数を返す。小数 7 桁（約 1cm）に丸める。"""
    n = 2**ZOOM

    def transform(coords: np.ndarray) -> np.ndarray:
        lon = (x + coords[:, 0] / extent) / n * 360 - 180
        lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (y + coords[:, 1] / extent) / n))))
        return np.round(np.column_stack([lon, lat]), 7)

    return transform


def clip_to_tile(geom, extent: int):
    """タイルの外にはみ出した部分（隣のタイルと重なる部分）を切り落とす。

    clip_by_rect は境界の上の点を落とすので、点は左上の辺を含み右下の辺を含まない範囲で選ぶ。
    境界の上の点は、どちらか一方のタイルの行にだけ入る。
    """
    if geom.geom_type in ("Point", "MultiPoint"):
        points = [p for p in shapely.get_parts(geom) if 0 <= p.x < extent and 0 <= p.y < extent]
        if not points:
            return shapely.Point()
        return points[0] if geom.geom_type == "Point" else shapely.MultiPoint(points)
    return shapely.clip_by_rect(geom, 0, 0, extent, extent)


def tile_rows(tile_id: int, data: bytes, columns: dict[str, list]) -> None:
    _, x, y = tileid_to_zxy(tile_id)
    tile = mapbox_vector_tile.decode(gzip.decompress(data), default_options={"y_coord_down": True})
    for layer, content in tile.items():
        if layer not in LAYERS:
            raise RuntimeError(f"知らないレイヤー {layer}（タイル {ZOOM}/{x}/{y}）")
        extent = content["extent"]
        allowed = {"vt_code", *LAYERS[layer]}
        for index, feature in enumerate(content["features"]):
            props = feature["properties"]
            unknown = props.keys() - allowed
            if unknown:
                raise RuntimeError(f"{layer} に知らない属性 {sorted(unknown)}（タイル {ZOOM}/{x}/{y}）")
            geom = clip_to_tile(shape(feature["geometry"]), extent)
            if geom.is_empty:
                continue
            geom = shapely.transform(geom, to_lonlat(x, y, extent))
            columns["layer"].append(layer)
            columns["tile_id"].append(tile_id)
            columns["tile_x"].append(x)
            columns["tile_y"].append(y)
            columns["feature_index"].append(index)
            for a in ATTRIBUTES:
                columns[a].append(props.get(a))
            columns["geometry"].append(shapely.to_wkb(geom))


def convert_chunk(source: str, tiles: list[tuple[int, int, int]], out: Path) -> int:
    columns = {name: [] for name in SCHEMA.names}
    for tile_id, offset, length in tiles:
        tile_rows(tile_id, read_range(source, offset, length), columns)
    table = pa.table(columns, schema=SCHEMA).sort_by([("layer", "ascending"), ("tile_id", "ascending")])
    partial = out.with_suffix(".partial")
    # レイヤーで絞り込むと行グループの統計で読み飛ばせるよう、レイヤーの順に並べて書く
    pq.write_table(table, partial, compression="zstd", row_group_size=65536)
    partial.rename(out)
    return table.num_rows


def convert(source: str, bbox: tuple[float, float, float, float] | None) -> None:
    feature_dir = OUT / "feature"
    feature_dir.mkdir(parents=True, exist_ok=True)
    tiles = zoom_tiles(source, bbox)
    chunks = [tiles[i : i + CHUNK] for i in range(0, len(tiles), CHUNK)]
    logger.info(f"  ズームレベル {ZOOM} のタイル {len(tiles):,} 枚を {len(chunks):,} 個に分けて読む")
    todo = [(i, c) for i, c in enumerate(chunks) if not (feature_dir / f"part-{i:05d}.parquet").exists()]
    # 1 つのプロセスが都市部の塊で数 GB 使うことがあるので、既定は CPU の半分（最大 8）にする
    workers = int(os.environ.get("BASE_MAP_WORKERS") or min(8, max(1, (os.cpu_count() or 2) // 2)))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(convert_chunk, source, c, feature_dir / f"part-{i:05d}.parquet") for i, c in todo]
        for done, future in enumerate(futures, 1):
            try:
                rows = future.result()
            except BaseException:
                # 待っている塊を取り消して、すぐ止める（with を抜けるときは既定で全部の塊を待つ）
                pool.shutdown(wait=True, cancel_futures=True)
                raise
            if done % 50 == 0 or done == len(futures):
                logger.info(f"  {done:,}/{len(futures):,}（直近 {rows:,} 行）")


# --- 取得 ---


def head(url: str) -> dict:
    req = Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    with urlopen(req, context=SSL_CONTEXT, timeout=60) as resp:
        return {"etag": resp.headers.get("ETag"), "last_modified": resp.headers.get("Last-Modified")}


def download(url: str, dest: Path) -> dict:
    """url を dest に書き、source_file の 1 行（paths 以外）を返す。大きいので読みながら sha256 を取る。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_suffix(".partial")
    digest = hashlib.sha256()
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, context=SSL_CONTEXT, timeout=600) as resp, open(partial, "wb") as f:
        headers = resp.headers
        while block := resp.read(16 * 1024 * 1024):
            digest.update(block)
            f.write(block)
    partial.rename(dest)
    return {
        "url": url,
        "page_url": PAGE_URL,
        "sha256": digest.hexdigest(),
        "bytes": dest.stat().st_size,
        "media_type": headers.get_content_type(),
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "etag": headers.get("ETag"),
        "last_modified": headers.get("Last-Modified"),
    }


def bbox_from_env() -> tuple[float, float, float, float] | None:
    value = os.environ.get("BASE_MAP_BBOX")
    if not value:
        return None
    lon0, lat0, lon1, lat1 = map(float, value.split(","))
    return lon0, lat0, lon1, lat1


def download_features(previous: dict | None) -> dict:
    """地物の Parquet を作り、PMTiles の source_file の行を返す。"""
    bbox = bbox_from_env()
    feature_dir = OUT / "feature"
    done = feature_dir / "_done"
    current = head(PMTILES_URL)
    # _done には変換した範囲（全国なら空）を書く。範囲だけを試したあとの全国の実行は取り直す
    scope = os.environ.get("BASE_MAP_BBOX", "")
    if previous and current["etag"] and previous["etag"] == current["etag"] and done.exists() and done.read_text() == scope:
        logger.info("  skip (PMTiles の ETag が前回と同じで、変換済み)")
        return previous
    if bbox:
        shutil.rmtree(feature_dir, ignore_errors=True)
        # 範囲だけを部分取得するので、ファイル全体の sha256 は取れない
        record = {
            "url": PMTILES_URL,
            "page_url": PAGE_URL,
            "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            **current,
        }
        convert(PMTILES_URL, bbox)
    else:
        local = OUT / "raw" / PMTILES_URL.rsplit("/", 1)[1]
        pending = local.with_suffix(".json")
        record = json.loads(pending.read_text()) if pending.exists() and local.exists() else None
        # 変換の途中で止まったときは、同じ PMTiles なら取り直さず、書き終えた Parquet の続きから変換する
        if not record or not current["etag"] or record["etag"] != current["etag"]:
            shutil.rmtree(feature_dir, ignore_errors=True)
            logger.info(f"  downloading {PMTILES_URL}...")
            record = download(PMTILES_URL, local)
            pending.write_text(json.dumps(record))
        convert(str(local), None)
        local.unlink()
        pending.unlink()
    done.write_text(scope)
    return {**record, "paths": [str(feature_dir)]}


# --- 地物種別コード ---


def code_rows(xlsx: Path) -> list[dict]:
    """注記分類コード・地物種別コード一覧の 2 つのシートから (layer, code, name, part) を取る。

    地物種別コードのシートは上 2 桁・名前を結合したセルで書いてあるので、上の行の値を引き継ぐ。
    同じレイヤーとコードが複数の行（ズームレベルで名前が違う）にあるときは最初の行を取る。
    """
    wb = openpyxl.load_workbook(xlsx)
    rows = []
    layer = None
    for r in wb["注記分類コード"].iter_rows(min_row=2, values_only=True):
        layer = r[0] or layer
        if isinstance(r[1], int):
            rows.append({"layer": layer, "code": r[1], "name": clean(r[2]), "part": None})
    layer = head2 = name = None
    for r in wb["地物種別コード"].iter_rows(min_row=3, max_col=6, values_only=True):
        if r[0]:
            layer, name = r[0], None
        if r[2] not in (None, "-"):
            head2 = str(r[2])
        if r[4] not in (None, "-"):
            name = clean(r[4])
        if r[3] is None:
            continue
        rows.append({"layer": layer, "code": int(head2 + f"{int(r[3]):02d}"), "name": name, "part": clean(r[5])})
    seen, unique = set(), []
    for row in rows:
        if (row["layer"], row["code"]) not in seen:
            seen.add((row["layer"], row["code"]))
            unique.append(row)
    if {row["layer"] for row in unique} - LAYERS.keys():
        raise RuntimeError(f"コード一覧に知らないレイヤーがある: {sorted({r['layer'] for r in unique} - LAYERS.keys())}")
    return unique


def clean(value: str | None) -> str | None:
    if value is None:
        return None
    text = " ".join(str(value).replace("　", " ").split())
    # 改行の前後で切れた語（「コンクリート、 堅固な」）をつなぐ
    return text.replace("、 ", "、") or None


def download_codes() -> dict:
    data, record = fetch_source(CODES_URL, PAGE_URL)
    xlsx = OUT / "raw" / "optbv_featurecodes.xlsx"
    xlsx.parent.mkdir(parents=True, exist_ok=True)
    xlsx.write_bytes(data)
    out = OUT / "code.parquet"
    rows = code_rows(xlsx)
    pq.write_table(pa.Table.from_pylist(rows), out)
    xlsx.unlink()
    logger.info(f"  地物種別コード {len(rows)} 件")
    return {**record, "paths": [str(out)]}


def download_base_map() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    record_path = OUT / "source_file.parquet"
    previous = source_file.read(record_path)
    features = download_features(previous.get(PMTILES_URL))
    codes = download_codes()
    source_file.write(record_path, [features, codes])
