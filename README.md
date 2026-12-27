# 国土地理院

国土地理院が公開する、全国の指定緊急避難場所・指定避難所の位置と対応する災害、全国・都道府県・市区町村の面積の推移、自然災害伝承碑の位置と伝承内容、日本の主な山岳の標高と、地図の地物（道路縁・道路中心線・建物・水涯線・等高線・行政界・注記など）の形を、SQL で検索・集計できるテーブルにしたデータセットです。

## 出典と利用条件

| 原典 | テーブル |
| --- | --- |
| [指定緊急避難場所データ](https://www.gsi.go.jp/bousaichiri/hinanbasho.html)（[全国データ配信](https://hinanmap.gsi.go.jp/)） | `disaster.emergency_evacuation_sites`・`disaster.designated_shelters` |
| [全国都道府県市区町村別面積調](https://www.gsi.go.jp/KOKUJYOHO/MENCHO-title.htm)（[過去の面積調](https://www.gsi.go.jp/KOKUJYOHO/OLD-MENCHO-title.htm)） | `geography.land_areas` |
| [自然災害伝承碑データ](https://www.gsi.go.jp/bousaichiri/denshouhi_datainfo.html) | `disaster.lore_monuments` |
| [日本の主な山岳標高](https://www.gsi.go.jp/kihonjohochousa/kihonjohochousa41139.html) | `geography.mountains` |
| [国土地理院最適化ベクトルタイル](https://github.com/gsi-cyberjapan/optimal_bvmap) | `base_map` スキーマのテーブル |

- [国土地理院コンテンツ利用規約](https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html)（公共データ利用規約 PDL 1.0）に従います。出典を明記すれば商用利用を含めて利用できます
- 最適化ベクトルタイルは基本測量成果ではありません（配布元の説明による）。出典は「国土地理院最適化ベクトルタイル」と書きます

## テーブル

| テーブル | 内容 |
| --- | --- |
| `disaster.emergency_evacuation_sites` | 指定緊急避難場所。切迫した災害の危険から命を守るために避難する場所で、市区町村が災害種別ごとに指定します |
| `disaster.designated_shelters` | 指定避難所。災害で住居を失った場合などに一定期間滞在して生活する施設です |
| `geography.land_areas` | 全国・都道府県・郡・市区町村・政令市の区の面積。1 行が 1 地域 × 1 時点 |
| `disaster.lore_monuments` | 自然災害伝承碑。過去の津波・洪水・火山災害・土砂災害などを伝える石碑やモニュメント |
| `geography.mountains` | 日本の主な山岳の山頂の位置と標高。1 行が 1 つの山頂 |
| `geography.source_file` | 取得したファイル（CSV・ZIP）。1 行が 1 つのファイル |
| `base_map.<レイヤー>` | 地図の地物。テーブルはタイルのレイヤーごと（下の「地図の地物」） |
| `base_map.code` | 地物種別コード・注記分類コードの名前 |
| `base_map.source_file` | 取り込みで取得したファイル（PMTiles とコード一覧） |

## 使い方

日野市の洪水に対応する指定緊急避難場所を数える（`site_id` の 2〜6 文字目が市区町村コードです）:

```sql
SELECT count(*) AS sites
FROM gsi.disaster.emergency_evacuation_sites
WHERE substr(site_id, 2, 5) = '13212' AND for_flood;
```

日野市の面積の推移を出す:

```sql
SELECT survey_date, area_km2
FROM gsi.geography.land_areas
WHERE area_code = '13212'
ORDER BY survey_date;
```

津波を伝える伝承碑を申請した市区町村ごとに数える:

```sql
SELECT city_code, count(*) AS monuments
FROM gsi.disaster.lore_monuments
WHERE is_tsunami
GROUP BY ALL
ORDER BY monuments DESC;
```

## 指定緊急避難場所・指定避難所

市区町村が提供したデータを国土地理院が全国で統合した CSV です。市区町村からの報告に基づいて随時更新されます。位置は経度・緯度のポイント（JGD2011、EPSG:6668 相当）で、緯度・経度が欠損する行は除いています。

`disaster.emergency_evacuation_sites` の列:

- site_id: 共通ID（市区町村コードを含む）
- prefecture_and_city: 都道府県名及び市町村名
- site_name: 施設・場所名
- address: 住所
- for_flood / for_landslide / for_storm_surge / for_earthquake / for_tsunami / for_large_fire / for_inland_flooding / for_volcano: 対応災害種別（洪水 / 崖崩れ・土石流・地滑り / 高潮 / 地震 / 津波 / 大規模な火事 / 内水氾濫 / 火山現象）
- same_address_as_shelter: 指定避難所との住所同一
- latitude / longitude: 緯度・経度
- geometry: 避難場所ポイント（EPSG:6668 / JGD2011）
- note: 備考
- source_sha256: この行を読んだ CSV の SHA-256。`geography.source_file` の sha256 と結合すると、取得した URL と日時を確認できます

`disaster.designated_shelters` の列:

- site_id: 共通ID（市区町村コードを含む）
- prefecture_and_city: 都道府県名及び市町村名
- site_name: 施設・場所名
- address: 住所
- same_address_as_evacuation_site: 指定緊急避難場所との住所同一
- additional_matters: その他市町村長が必要と認める事項
- accepted_evacuees: 受入対象者
- latitude / longitude: 緯度・経度
- geometry: 避難所ポイント（EPSG:6668 / JGD2011）
- note: 備考
- source_sha256: この行を読んだ CSV の SHA-256

`geography.source_file` は取得したファイルの一覧です。1 行が 1 つのファイルで、URL・掲載ページ・sha256・取得日時を持ちます。どのテーブルも各行に、その行を読んだファイルの `source_sha256` を持ちます。

## 面積

電子国土基本図の海岸線と市区町村界で囲まれた範囲を測ったもので、河川と湖沼は陸域に含みます。2014 年から 2018 年は年 1 回（10 月 1 日時点）、2019 年 7 月 1 日時点以降は四半期ごとです（2020 年 4 月 1 日時点は中止）。その時点に存在しなかった地域の行はありません。

取り込みのたびに[過去の面積調の CSV 一覧](https://www.gsi.go.jp/KOKUJYOHO/OLD-MENCHO-title.htm#csv)を確認し、ファイル名の年月が最新の CSV と過去 2 期間の CSV を読みます。UTF-8（BOM あり・なし）と CP932 に対応しています。必要なリンクがない場合や、地域の見出し、面積と備考の時点の組み合わせ、列数が想定と異なる場合は取り込みを停止します。

- survey_date: 時点
- area_code: 標準地域コード（5桁。全国・都道府県の内訳・市区町村外の行は NULL）
- area_type: 地域の種別（全国 / 都道府県 / 都道府県の内訳 / 郡・支庁等 / 市区町村 / 政令市の区 / 市区町村外）
- prefecture: 都道府県名
- county: 郡・支庁・振興局等
- area_name: 地域名（政令市の区は「札幌市中央区」の形）
- area_km2: 面積（k㎡。公表単位ごとに小数第三位を四捨五入）
- is_reference_value: 参考値（境界未定部を持ち、面積が便宜上の概算であれば TRUE）
- note: 備考（面積から除いている区域や、どの合計に含まれるかの注記）
- source_sha256: この行を読んだ CSV の SHA-256

- 政令市とその区、都道府県とその市部・郡部は別の行として並びます。合計するときは `area_type` で絞ってください
- 「市区町村外」は所属未定の埋立地・島と、市町村の面積に含めない湖沼（然別湖・風蓮湖・八郎潟調整池の一部・本栖湖・児島湖など）です
- 元データに注記の無い時点があり、2026 年 4 月 1 日時点の `note` はすべて NULL です

### 2026-12-27 の修正

`gsi.geography.land_areas` の取得先を 2026 年 4 月の CSV に、文字コードを CP932 に固定していたため、7 月以降のデータを取得できず、UTF-8（BOM 付き）の 10 月の CSV も読み込めませんでした。修正後の取り込みで、2026-07-01 と 2026-10-01 が各 2,406 行、計 4,812 行増えることを確認しました。4 月の CSV と共通の 10 時点 24,060 行は地域・面積・備考がすべて一致しました。

## 自然災害伝承碑

市区町村からの申請に基づいて地理院地図に掲載された碑です。地理院地図に載っている碑の写真は含みません。

- monument_id: ID（先頭5桁が掲載を申請した市区町村のコード）
- city_code: 掲載を申請した市区町村のコード（5桁。碑の所在地の市区町村と違うことがある）
- monument_name: 碑名
- erected_year_label: 建立年（原文。「不明」「1940頃」なども含む）
- erected_year: 建立年（原文が西暦4桁のときだけ。それ以外は NULL）
- address: 所在地
- disaster_name: 災害名（同じ災害でも碑ごとに表記が違うことがある）
- disaster_type: 災害種別（洪水・土砂災害・高潮・地震・津波・火山災害・その他 を「・」でつないだ文字列）
- is_flood / is_landslide / is_storm_surge / is_earthquake / is_tsunami / is_volcano / is_other: 災害種別に洪水 / 土砂災害 / 高潮 / 地震 / 津波 / 火山災害 / その他 を含む
- lore: 伝承内容
- latitude / longitude: 緯度・経度
- geometry: 伝承碑ポイント
- published_date: 公開日
- last_revised_date: 最終修正公開日（修正していない碑は NULL）
- restriction: 制限事項（写真の二次利用の申請先や、建立場所への立ち入りの許可）
- source_sha256: この行を読んだ ZIP の SHA-256

- 掲載は市区町村の申請によるため、碑が無い市区町村と申請していない市区町村は区別できません
- `city_code` は申請した市区町村のコードで、碑の所在地と違うことがあります（宮古市のコードで所在地が山田町の碑があります）。所在地で数えるときは `address` も確認してください
- 同じ災害でも碑ごとに災害名の表記が違うことがあります。災害で集計するときは `disaster_name` の完全一致に頼らず、`disaster_type` や `is_*` の列を使ってください

## 日本の主な山岳標高

1 行が 1 つの山頂です。

- mountain_id / index_number: 配布データの連番 / 索引番号（同じ山に山頂が複数あるときは 14-1 のように枝番付き）
- mountain_index: 索引番号から枝番を除いた番号（山の通し番号。1003 通り）
- mountain_name / peak_name: 山名 / 山頂名（山名に添えられている行だけ。例 富士山の剣ヶ峯、大雪山の旭岳）
- mountain_name_kana / peak_name_kana: 山名よみ / 山頂名よみ
- elevation_m: 標高（m、整数）
- point_type: 標高の出どころ（三角点・標高点・測定点）
- prefectures / prefecture_list: 都道府県（複数にまたがる山は空白区切りの文字列 / リスト）
- latitude / longitude: 緯度・経度
- geometry: 山頂ポイント
- source_sha256: この行を読んだ CSV の SHA-256

- 都道府県をまたぐ山は 1 行で、県ごとには分かれていません。県で絞るときは `list_contains(prefecture_list, '長野県')` を使います

## 地図の地物

国土地理院最適化ベクトルタイル（全国 1 ファイルの PMTiles）のうち、最も詳しいズームレベル 16 のタイルをすべて読み、地物を経緯度の形にしたものです。元は数値地図（国土基本情報）の地図情報で、縮尺レベル 25000 か 2500 かは地域で違います。

- 1 行は 1 つの地物の、ズームレベル 16 のタイル（約 600m 角）1 枚に入る部分です。タイルの境界をまたぐ道路や建物は、タイルごとの行に分かれています。形は境界で切ってあるので、隣のタイルの行と重なりません
- タイルの地物には ID が無いので、行は tile_x・tile_y・feature_index（タイルの中の順番）で区別します。配布元がタイルを作り直すと変わります
- 配布元は試験公開としていて、URL・データ構造・属性が変わることがあります

| テーブル | タイルのレイヤー | 内容 |
| --- | --- | --- |
| `road_edge` | RdEdg | 道路縁 |
| `road` | RdCL | 道路中心線（道路の分類・幅員の区分・有料区分） |
| `road_component` | RdCompt | トンネル内の道路・分離帯 |
| `building` | BldA | 建築物の外形 |
| `railway` | RailCL | 鉄道中心線（地下・橋などの状態、事業者の種類、単線・複線） |
| `rail_track` | RailTrCL | 軌道の中心線 |
| `water_line` | WL | 水涯線 |
| `water_area` | WA | 水域 |
| `coastline` | Cstline | 海岸線 |
| `river` | RvrCL | 河川中心線（一条河川・人工水路・用水路） |
| `water_structure_line` / `water_structure_area` | WStrL / WStrA | ダム・桟橋・せき・水門・滝 |
| `water_symbol_line` | WRltLine | 航路・流水方向 |
| `contour` | Cntr | 等高線（標高） |
| `isobath` | Isbt | 湖池の等深線（水深） |
| `terrain_line` / `terrain_area` | TpgphLine / TpgphArea | 崖・岩などの地形の線、湿地・万年雪・砂礫地 |
| `structure_line` / `structure_area` | StrctLine / StrctArea | 高塔・坑口、巨大構造物・タンク |
| `admin_boundary` | AdmBdry | 行政区画界線 |
| `admin_area` | AdmArea | 行政区画 |
| `special_area_boundary` | SpcfArea | 特定地区界 |
| `power_line` | PwrTrnsmL | 送電線 |
| `annotation` | Anno | 注記（地名・施設名・標高値など） |

範囲で引くときは、tile_x・tile_y でも絞ると読む行グループが減って速くなります。経度 lng・緯度 lat のタイル番号は `tile_x = floor((lng + 180) / 360 * 65536)`、`tile_y = floor((1 - asinh(tan(radians(lat))) / pi()) / 2 * 65536)` です。

美濃市役所のあたり 300m 四方の道路縁を出す:

```sql
SELECT type, subtype, geometry
FROM gsi.base_map.road_edge
WHERE tile_x BETWEEN 57690 AND 57691
  AND tile_y BETWEEN 25836 AND 25837
  AND ST_Intersects(geometry, ST_MakeEnvelope(136.9060, 35.5434, 136.9093, 35.5461));
```

## 更新

```bash
uv sync
bash scripts/build.sh                       # disaster と geography のスキーマだけ（毎月の Sync と同じ）
SYNC_MODE=base_map bash scripts/build.sh    # 地図の地物（手元で作る）
```

## ライセンス

このリポジトリのコードのライセンスは [MIT](LICENSE.md) です。データには適用されません。データの利用条件は、出典の説明を確認してください。
