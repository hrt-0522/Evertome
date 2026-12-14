# 0099. 本をまたいだ費用の問い合わせは、Collector を待たずに今の記録で作り、読む元を口で差し替える

- 日付：2026-12-14
- 状態：採用

## 状況

画面のコンソール化（Console Home の「今月の費用」と 14 日の推移、本の Overview の「この本の費用」）が、本をまたいで日ごとの費用を読む口を必要としている。今あるのは本ごとの `GET /books/{b}/runs` の実行ごとの合計（#505）だけで、本をまたげず、チャット・要件定義などの仕事（`books/<本>/jobs/`）の費用も入らない。

観測の移り方（[design/observability.md](../design/observability.md)）では、品質と費用の画面は Collector の日付ごとのファイル（移り方 3、#381）を DuckDB で読む前提だった（#382）。Collector は Mac での常駐が要り、すぐには入らない。

## 決定

- 問い合わせの口 `DailyUsageQuery`（`observability/domain/ports.py`）を観測の基盤に置き、今は全部の本の `runs/*/spans.jsonl` と `jobs/*/spans.jsonl` を DuckDB でその場で読む実装（`UsageQueries`）にする（[0092](0092-duckdb-reads-records-in-place.md)）。#381 のあとは、読む元を Collector の日付ごとのファイルに差し替える。
- 日は、読む人の時差（`utc_offset_minutes`）で区切る。サーバーの時間帯にも、UTC の日にも固定しない。
- 数えるのはエージェントのスパン（`graphloop.kind = agent`）だけ。費用はサブスクでも API の値段で数えた目安（今の `cost_usd` と同じ）。
- LLM の採点役の費用（`books/.evaluations/`）は入れない。点で始まる置き場は本ではない。
- 操作は `GET /usage/daily`（`get_daily_usage`）。品質のメトリクスと `/quality` の画面は #382 のまま。

## 理由

- 画面が今要る数を、置き場を増やさずに出せる（記録をその場で読むだけ）。
- 口を観測の基盤に置いたので、読む元を替えても API と画面は変わらない。
- 画面の利用者は日本にいるが、日の区切りを決めるのは読む側。時差を受け取れば、サーバーをどこに置いても同じ答えになる。

## ほかの案

- 画面で本ごとの `GET /runs` を全部の本について呼んで足す：本の数だけ問い合わせが増え、仕事の費用が入らない。
- #381 を待つ：Mac での常駐が要り、画面の作業が止まる。
- 日を UTC で固定する：日本の朝 9 時前の費用が前の日に入り、画面の「今日」と合わない。

## 結果

- `GET /usage/daily?until&days&utc_offset_minutes`（until から days 日ぶん、1〜366 日）。始まりと終わりを別々に受け取らないので、逆さまの期間は指定できない（約束の検査 schemathesis が「形に合うのに断る」を見つけたため、形だけで正しさが決まる指定にした）。
- 書きかけの最後の行は数えない（#505 と同じ）。
- #382 の残り（品質のメトリクス・`/quality`）は、この口の横に同じ形で足す。

## 出典

- [#534](https://github.com/hrt-0522/evertome/issues/534)・[#382](https://github.com/hrt-0522/evertome/issues/382)・[#381](https://github.com/hrt-0522/evertome/issues/381)
- 画面のコンソール化のスレッドからの依頼（2026-12-14）
