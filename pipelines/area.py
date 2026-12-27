"""国土地理院 全国都道府県市区町村別面積調のダウンロード。

面積調の CSV は時点ごとに「面積」「備考」の2列が横に並ぶ。
ファイルは期間で3つに分かれていて、時点の列の並びがそれぞれ違うので、
ここで縦持ち（1行 = 1地域 × 1時点）の UTF-8 CSV にまとめてから dbt に渡す。

データソース: 全国都道府県市区町村別面積調
https://www.gsi.go.jp/KOKUJYOHO/OLD-MENCHO-title.htm#csv
"""

import codecs
import csv
import io
import logging
import re
import time
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from pipelines import source_file
from pipelines.fetch import fetch, fetch_source
from shared.fetch import replacing

logger = logging.getLogger("pipelines")

PAGE_URL = "https://www.gsi.go.jp/KOKUJYOHO/OLD-MENCHO-title.htm"
CURRENT = re.compile(r"R(\d+)_(\d{2})_mencho\.csv")
ARCHIVES = ("R1_R5_mencho.csv", "H26_H30_mencho.csv")
REGION_COLUMNS = ["標準地域コード", "都道府県", "郡･支庁･振興局等", "市区町村"]

OUTPUT = "municipality_area.csv"

HEADER_ROW = 4

ERA_START = {"平成": 1988, "令和": 2018}

# 時点の見出し。例: 令和8年4月1日(k㎡) / 令和元年10月1日面積(k㎡) / 令和元年7月面積(k㎡) / 平成30年面積(k㎡)
LABEL_RE = re.compile(r"^(平成|令和)(元|\d+)年(?:(\d+)月(?:(\d+)日)?)?(?:面積)?\(k㎡\)$")


def parse_survey_date(label: str) -> date:
    """見出しから時点の日付を返す。月日が無い見出しは年1回実施の10月1日時点、日が無いものは1日。"""
    m = LABEL_RE.match(label)
    if not m:
        raise ValueError(f"unexpected column label: {label!r}")
    era, year, month, day = m.groups()
    y = ERA_START[era] + (1 if year == "元" else int(year))
    if month is None:
        return date(y, 10, 1)
    return date(y, int(month), int(day or 1))


class SurveyLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        url = urljoin(PAGE_URL, dict(attrs).get("href") or "")
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc != urlsplit(PAGE_URL).netloc:
            return
        filename = Path(parts.path).name
        if filename in ARCHIVES or CURRENT.fullmatch(filename):
            self.links[filename] = url


def latest_date(filename: str) -> date:
    match = CURRENT.fullmatch(filename)
    if not match:
        raise ValueError(f"面積調のファイル名が不正です: {filename}")
    year, month = match.groups()
    return date(ERA_START["令和"] + int(year), int(month), 1)


def survey_links(page: str) -> dict[str, str]:
    parser = SurveyLinks()
    parser.feed(page)
    parser.close()
    links = parser.links
    current = [name for name in links if CURRENT.fullmatch(name)]
    if not current or not all(name in links for name in ARCHIVES):
        raise RuntimeError(f"面積調の CSV リンクが不足しています: {PAGE_URL}")
    latest = max(current, key=latest_date)
    return {name: links[name] for name in (latest, *ARCHIVES)}


def decode_csv(data: bytes) -> str:
    if data.startswith(codecs.BOM_UTF8):
        return data.decode("utf-8-sig")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp932")


def expected_dates(filename: str) -> list[date]:
    if filename == "H26_H30_mencho.csv":
        return [date(year, 10, 1) for year in range(2018, 2013, -1)]
    if filename == "R1_R5_mencho.csv":
        first, last = date(2019, 7, 1), date(2023, 10, 1)
    else:
        first, last = date(2024, 1, 1), latest_date(filename)
        if last < first or last.month not in (1, 4, 7, 10):
            raise ValueError(f"面積調の時点が不正です: {filename}")
    # 2020 年 4 月の調査は中止。
    return [
        date(year, month, 1)
        for year in range(last.year, first.year - 1, -1)
        for month in (10, 7, 4, 1)
        if first <= date(year, month, 1) <= last and (year, month) != (2020, 4)
    ]


def melt(text: str, filename: str, sha256: str) -> list[list[str]]:
    rows = csv.reader(io.StringIO(text), strict=True)
    for _ in range(HEADER_ROW):
        next(rows, None)
    header = next(rows, [])
    dates = expected_dates(filename)
    if header[:4] != REGION_COLUMNS or len(header) != 4 + 2 * len(dates):
        raise ValueError(f"{filename}: 地域の見出しまたは時点の列数が不正です")

    periods = []
    for i, expected in enumerate(dates):
        column = 4 + 2 * i
        label, remark = header[column:column + 2]
        period = re.sub(r"(?:面積)?\(k㎡\)$", "", label)
        if parse_survey_date(label) != expected or remark != period + "備考":
            raise ValueError(f"{filename}: {expected} の見出しが不正です: {label}, {remark}")
        periods.append((column, period, expected.isoformat()))

    out = []
    for row in rows:
        if not any(row):
            continue
        if len(row) != len(header):
            raise ValueError(f"{filename}: {rows.line_num} 行目の列数が不正です")
        for column, period, survey_date in periods:
            out.append([
                filename, sha256, period, survey_date, *row[:4], row[column], row[column + 1]
            ])
    if not out:
        raise ValueError(f"{filename}: 面積の行がありません")
    return out


def download_area_data(dest_dir: str) -> None:
    """配布ページを毎回確認し、最新の CSV と過去の CSV を縦持ちにまとめる。"""
    links = survey_links(fetch(PAGE_URL).decode("utf-8"))
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    out_path = dest / OUTPUT
    record_path = source_file.path_for(dest, "area")
    rows = []
    sources = []
    for filename, url in links.items():
        time.sleep(1)
        logger.info(f"  downloading {filename}...")
        data, source = fetch_source(url, PAGE_URL)
        rows.extend(melt(decode_csv(data), filename, source["sha256"]))
        # 3 ファイルを 1 つの CSV にまとめるので、行との突き合わせは paths ではなく各行の source_sha256 で行う
        sources.append({**source, "paths": []})

    # CSV の置き換え後に古い取得記録が残らないようにする
    record_path.unlink(missing_ok=True)
    with replacing(out_path) as partial, open(partial, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "source_file",
                "source_sha256",
                "survey_label",
                "survey_date",
                "area_code",
                "prefecture",
                "county",
                "municipality",
                "area_km2",
                "remark",
            ]
        )
        writer.writerows(rows)
    source_file.write(record_path, sources)
    logger.info(f"  {OUTPUT} ready in {dest} ({len(rows)} rows)")
