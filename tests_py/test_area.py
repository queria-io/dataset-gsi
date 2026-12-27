import csv
import pytest

from pipelines import area, source_file

HEADER = "標準地域コード,都道府県,郡･支庁･振興局等,市区町村"
LABEL = "令和8年10月1日"
PAGE = b"""
<a href="MENCHO/backnumber/R8_10_mencho.csv">CSV</a>
<a href="MENCHO/backnumber/R8_04_mencho.csv">CSV</a>
<a href="MENCHO/backnumber/R1_R5_mencho.csv">CSV</a>
<a href="MENCHO/backnumber/H26_H30_mencho.csv">CSV</a>
"""


def survey(labels):
    columns = "".join(f",{label}(k㎡),{label}備考" for label in labels)
    return f"\n\n\n\n{HEADER}{columns}\n全国面積,,," + ",377973.44," * len(labels)


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-8", "cp932"])
def test_decode(encoding):
    text = survey([LABEL])
    assert area.decode_csv(text.encode(encoding)) == text


def test_refresh(tmp_path, monkeypatch):
    (tmp_path / area.OUTPUT).touch()
    record = source_file.path_for(tmp_path, "area")
    record.parent.mkdir()
    record.touch()
    monkeypatch.setattr(area, "fetch", lambda url: PAGE)
    files = {
        "R8_10_mencho.csv": survey([
            f"令和{y}年{m}月1日" for y in (8, 7, 6) for m in (10, 7, 4, 1)
        ]).encode("utf-8-sig"),
        "R1_R5_mencho.csv": survey([
            f"令和{y}年{m}月1日" for y in range(5, 0, -1) for m in (10, 7, 4, 1)
            if (y, m) not in {(1, 1), (1, 4), (2, 4)}
        ]).encode("cp932"),
        "H26_H30_mencho.csv": survey([f"平成{y}年" for y in range(30, 25, -1)]).encode("cp932"),
    }

    def fetch_source(url, page_url):
        return files[url.split("/")[-1]], {"url": url, "sha256": "abc"}

    monkeypatch.setattr(area, "fetch_source", fetch_source)
    monkeypatch.setattr(area.time, "sleep", lambda seconds: None)
    area.download_area_data(str(tmp_path))
    with (tmp_path / area.OUTPUT).open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 34
    assert rows[0]["survey_date"] == "2026-10-01"
    assert rows[1]["survey_date"] == "2026-07-01"
    assert {url.split("/")[-1] for url in source_file.read(record)} == set(files)


def test_missing_link_even_with_existing_output(tmp_path, monkeypatch):
    (tmp_path / area.OUTPUT).touch()
    record = source_file.path_for(tmp_path, "area")
    record.parent.mkdir()
    record.touch()
    monkeypatch.setattr(area, "fetch", lambda url: b"")
    with pytest.raises(RuntimeError):
        area.download_area_data(str(tmp_path))


def test_new_year_and_relative_link():
    page = PAGE.decode() + '<a href="/new/R10_01_mencho.csv?d=1">CSV</a>'
    links = area.survey_links(page)
    assert links["R10_01_mencho.csv"] == "https://www.gsi.go.jp/new/R10_01_mencho.csv?d=1"
    assert "R8_10_mencho.csv" not in links


@pytest.mark.parametrize("missing", ["R1_R5", "H26_H30", "R8"])
def test_incomplete_page(missing):
    with pytest.raises(RuntimeError):
        area.survey_links(PAGE.decode().replace(missing, "unknown"))


FIRST = "令和6年1月1日"
SECOND = "令和6年4月1日"


@pytest.mark.parametrize(("month", "text"), [
    ("01", survey([FIRST]).replace("市区町村", "地名")),
    ("01", survey([FIRST]).replace("1月1日備考", "7月1日備考")),
    ("01", survey([FIRST]).replace("(k㎡)", "(ha)")),
    ("01", survey([FIRST]).removesuffix(",")),
    ("01", survey([FIRST]).split("全国面積")[0]),
    ("01", survey([])),
    ("01", survey([SECOND])),
    ("04", survey([SECOND, SECOND])),
    ("04", survey([FIRST, SECOND])),
    ("04", survey([SECOND])),
])
def test_invalid_layout(month, text):
    with pytest.raises(ValueError):
        area.melt(text, f"R6_{month}_mencho.csv", "abc")
