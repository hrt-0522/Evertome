# 0092. DuckDB は記録のファイルをその場で読む問い合わせの道具にし、置き場にはしない

- 日付：2026-12-14
- 状態：採用（[0037](0037-otlp-and-contracts-first.md) の「DuckDB で読む」を具体にする。入れるのは #505・#506）

## 状況

[0037](0037-otlp-and-contracts-first.md) と design/observability.md は、本をまたいだ分析を DuckDB で行うと書いていたが、依存にもコードにも入っていなかった。観測の集計は、画面を開くたびに Python で `spans.jsonl` を全部読んで足していた（`workflow/tracing/metrics.py`）。評価の採点の記録（`books/.evaluations/<本>.jsonl`）は、点の推移や設定ごとの比較を出す仕組みがなかった。

本人は 2026-12-14 に、評価と観測で DuckDB を組み込みの SQL の分析の道具として使うこと、原則として置き場にせず、今の記録に事前に取り込まずに SQL で直接読むこと、両基盤の分析とデータの読み方の責任を分け、DuckDB を前提にした行き過ぎた共通化を避けることを指示した。

## 決定

- DuckDB は問い合わせの道具として、観測と評価のそれぞれの adapters の中で使う。DuckDB の中に表を作って取り込まない。データベースのファイルも持たない（その都度、メモリの中で開く）。
- 読むのは、今の記録の形のまま：スパン（`books/<本>/runs/<実行>/spans.jsonl`）、Collector が書く日付ごとの OTLP の JSON Lines（#381 のあと）、採点の記録（`books/.evaluations/<本>.jsonl`）。閉じた月の観測の記録は Parquet にし、同じ SQL で読む（design/observability.md の「月ごとに圧縮」をこの形にする）。CSV の記録はないので、読む口を作らない。
- SQL は問いごとに決まったものを adapters に書き、値は引数で渡す。外から SQL を受け取らない。開くときに `allowed_directories` で記録の置き場だけを許してから `enable_external_access=false` にする（この順でないと設定できない）。
- 列の形は約束 2（記録の形。#502）の型から決めて渡し、形を推測させない。名前の一覧のバージョン（`NAMES_VERSION`）で形の変わり目を見分ける。書きかけの最後の行は空の行として読まれるので、捨てる。
- 観測と評価で読む部品を共通にしない。共通にしてよいのは「置き場だけを許して開く」数行で、それも重なりが 3 か所になるまでは書き写す。
- 今動いているもの（実行中のエージェント）は DuckDB で読まない。実行の状態の API から出す。
- 入れるときは、今の Python の集計と同じ答えになることをテストで確かめてから差し替える。

## 理由

- 記録はもう JSON Lines で残っていて、DuckDB はそれを取り込まずに `read_json` の glob で本や実行をまたいで読める。置き場を増やさないので、記録の正本は 1 つのまま（ファイル）で、壊れても作り直すものがない。
- 決まった SQL と置き場だけの許可にするのは、DuckDB が既定ではどのファイルでも読めるため（[Securing DuckDB](https://duckdb.org/docs/stable/operations_manual/securing_duckdb/overview)）。
- 共通の読み方を先に作ると、観測と評価の問いが変わるたびに両方を直すことになり、基盤を分けた意味が薄れる（[0091](0091-platforms-first-layers-inside.md)）。

## ほかの案

- DuckDB のデータベースのファイルに取り込んで持つ：記録の正本が 2 つになり、書き込みの順番とロックの心配が増える。読む速さが足りなくなったら、Parquet への変換で足りるかを先に確かめる。
- Python の集計のまま：本や実行が増えるほど遅く、問いごとに集計のコードが増える。
- 時系列のデータベースや外の分析の道具に送る：Collector から配ればいつでも足せる。今は置き場を増やさない。

## 結果

- 2026-12-14 に DuckDB 2.0.1 で、仮の `spans.jsonl` 2 冊分を glob で読み、点の入った属性名（`gen_ai.agent.name`）を `attributes->>'$."gen_ai.agent.name"'` で取り出してエージェント別の費用と失敗率を集計できること、置き場の外のファイルを読む SQL が断られることを確かめた。
- 依存が 1 つ増える（#505 のあと、Mac では `uv sync` とサーバーの起こし直しが要る）。Tauri のアプリに同梱するかは、そのとき決める。

## 出典

- [#501](https://github.com/hrt-0522/evertome/issues/501)
- 2026-12-14 本人の指示書「Evertome アーキテクチャ改善指示」の 5 節
- [Securing DuckDB](https://duckdb.org/docs/stable/operations_manual/securing_duckdb/overview)
- [Loading JSON](https://duckdb.org/docs/stable/data/json/loading_json)（DuckDB）
- [duckdb（PyPI）](https://pypi.org/project/duckdb/)
