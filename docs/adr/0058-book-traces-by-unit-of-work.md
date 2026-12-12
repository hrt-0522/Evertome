# 0058. 本 1 冊のトレースは、仕事の単位の一覧から開き、試行の木に周ごとの判定を並べる

- 日付：2026-12-12
- 状態：採用（#349）

## 状況

本人（2026-12-11）は「本を選んだときのトレースが多すぎて見にくい」と言った。実行のトレースのタブ（`pages/TracePage.tsx`）は、実行 1 つのスパンを全部、滝の図に並べる。実行は何日も続くので数千行になり、「この章はなぜ不合格か」「どこで時間を使ったか」（[design/ui.md](../design/ui.md) 9 節のトレースの問い）にすぐ答えられない。[0057](0057-trace-per-unit-of-work.md) でトレースを仕事の単位（章の 1 試行・修正項目の 1 試行）に切ったので、その単位で見せられる。ui.md 2 節は、トレースを全体の画面（`/traces`、本で絞るときは `?book=`）にし、本の中に写しを作らないと決めている。

## 決定

1. API に `GET /books/{b}/traces`（`list_traces`）と `GET /books/{b}/traces/{trace_id}`（`get_trace`）を足す。一覧は仕事の単位の要約（試行の名前・章・試行・周の数・結果・役・時刻・スパンの数）を新しく始めた順に返し、章・役・結果・期間（始めた日）でサーバーが絞り込み、区切って返す。1 つは要約・スパン（頭と入れ子、終わったものと開いているもの）・章の試行なら周ごとの判定（`write/rounds/`。章の API と同じ形）を返す。`trace_id` は単位の頭のスパンの ID
2. 単位の切り出しはエンジンの読み手（`RunReader.trace_units`・`unit_spans`）が行う。単位の頭は `graphloop.trace.unit` の付いたグラフのスパン。#348 より前の記録には印がないので、本の層が渡す単位のグラフ（`own_trace` のグラフ）に子グラフとして入ったスパンを頭にする。索引は実行ごとに `spans.jsonl` と `live.json` が変わったときだけ作り直す
3. 画面は全体の案内に「トレース」を置き、`/traces?book=…&chapter=…&role=…&result=…&since=…&until=…` に一覧、`/traces/{trace}?book=…` に 1 つ。絞り込みは URL の search（TanStack Router の `validateSearch`）に残し、ブックマーク・共有できる。今は本を 1 冊選ぶ。本をまたいで並べるのは #380
4. 1 つのページは、左にスパンの木（はじめはエージェントの中を畳む）、関門と検査役のスパンの横にその周の判定（関門はその周の合否と指摘の数）。右に選んだスパンの中身（生ログへ）と、周ごとの判定と指摘。実行 1 つ分のトレースへのリンクと、既製の道具で探すためのトレース ID を出す
5. 章 1 つのページから「この章のトレース」で、章で絞った一覧へ飛ぶ（本の中に写しを作らない）
6. 実行のトレースのタブは、観測の画面がそろうまで残す（ui.md 11 節）。滝の図（`Waterfall`）は両方で使い、行を一覧（`list`）、スパンの名前をボタンにした（キーボードで選べる）

## 理由

- 問い（なぜ不合格か）の単位が章の 1 試行なので、試行の一覧から入れば、数千行を見ずに済む。1 試行のスパンは多くても数百で、畳めば数十行になる。見えている行だけ描く仕組み（仮想化）は、この大きさでは要らない
- 絞り込みをサーバーで行い区切って返すと、実行が増えても画面が全部を読まない
- 前の記録（本人の 8 冊はすべて #348 より前）も子グラフの段で分けられるので、新しい実行を待たずに今の本で使える
- 判定はスパンではなく周の記録（`write/rounds/`）が正本。スパンの横に並べると、どのエージェントの出力がどの指摘になったかが 1 画面で分かる
- 絞り込みを URL に残すと、ブラウザの戻る・ブックマーク・人に渡すが、そのまま使える（ui.md 4 節）

## ほかの案

- 実行のトレースのタブを畳んで見せる：単位で分かれず、何日分のスパンを読むことは変わらない
- 本の中に `/books/{b}/traces` を作る：ui.md 2 節の「写しを作らない」に反し、本をまたいだ一覧（#380）とページが 2 つになる
- 単位の索引をファイルに書いておく：書き手（ループ）と読み手（画面）の約束が増える。今は読み手のメモリの索引で足りる。本をまたいで集めるとき（#380）に、DuckDB で読む形（[design/observability.md](../design/observability.md)）とあわせて決める
- スパンを自由に探す画面を作る：ui.md 9 節どおり既製の道具に任せる。今はトレース ID を出すだけで、道具へのリンクは送り先の道具を決めたとき（観測の移り方 3）に足す

## 結果

- エンジン：`workflow/runtime/reader.py` の `trace_units`・`unit_spans`・`span_index`
- 本の層：`application/traces.py`（`UNIT_GRAPHS`・`trace_list`・`trace_detail`）。API：`routers/traces.py`・`schemas/traces.py`、要件 FR-OB-06（[product/requirements.md](../product/requirements.md)）
- 画面：`pages/TracesPage.tsx`・`TraceDetailPage.tsx`、`lib/traceVerdicts.ts`、`lib/router.ts` の `tracesLink`・`traceLink`・`parseTraceSearch`、`routes.tsx`、`components/trace/Waterfall.tsx`。チャット欄のページの名前に traces・trace を足した
- テスト：`tests/workflow/runtime/test_reader.py`、`tests/entrypoints/api/test_traces_api.py`、`web/src/lib/traceVerdicts.test.ts`・`router.test.ts`、画面 `tests/entrypoints/api/test_screen_traces.py`（axe を含む）、狭い画面と axe に `/traces` を足した
- 設計書は [design/ui.md](../design/ui.md) 10・11 節、[design/clients/web.md](../design/clients/web.md)、[design/components.md](../design/components.md) 5.1 節、[design/observability.md](../design/observability.md) の画面。使い方（manual）の 2 節・8.7 節・21.1・21.7・21.14〜21.15 節

## 出典

- Nielsen Norman Group「10 Usability Heuristics for User Interface Design」（6. 思い出させず見せる） https://www.nngroup.com/articles/ten-usability-heuristics/
- AWS Cloudscape「Table view」（絞り込みとページ送りの一覧から詳細へ） https://cloudscape.design/patterns/resource-management/view/table-view/
- TanStack Router「Search Params」（URL の search を状態にする） https://tanstack.com/router/latest/docs/framework/react/guide/search-params
- OpenTelemetry「Traces — Span Links」 https://opentelemetry.io/docs/concepts/signals/traces/#span-links
