# 0057. トレースは仕事の単位（章の 1 試行・修正項目の 1 試行）で切り、実行とリンクでつなぐ

- 日付：2026-12-12
- 状態：採用（#348）。[0037](0037-otlp-and-contracts-first.md) の「トレースの単位」の推奨を決まりにする

## 状況

1 実行が 1 トレースだった。実行は利用枠の待ちを挟んで何日も続き、1 冊を書く実行は数千のスパンになる。画面のトレースでも既製の道具でも開くのが重く、本人も「本を選んだときのトレースがいっぱい出て見にくい」と言った（2026-12-11）。[design/observability.md](../design/observability.md) には仕事の単位で切る推奨があったが、#334（OpenTelemetry の API に出す）では単位を変えなかった。画面の問い（[design/ui.md](../design/ui.md) の「この章はなぜ不合格か」）も、章の 1 試行の単位で答えたい。

## 決定

1. エンジンのグラフに `own_trace` を足す。付けたグラフに子グラフとして入るたびに、新しいトレースを始める。エンジンは単位の中身（章・修正項目）を知らない。本の層が、章の試行（`chapter`）と修正項目の試行（`revision`）に付ける
2. 新しいトレースの ID はチェックポイントの段（`Frame.trace_id`）に置き、止めて再開しても同じトレースに続ける。前のバージョンのチェックポイントの段（ID のない段）は、今までどおり実行のトレースに続ける。グラフのバージョンは変えない（形は同じで、再開を断る理由がない）
3. 単位の頭のスパンと、それを呼んだ実行のノード（`subgraph chapter` など）を、スパンのリンク（span link）で両方向につなぐ。OpenTelemetry の側では、頭は親のない根にする
4. `spans.jsonl` では、頭の `parent_span_id` に呼んだノードを残し、`links` にもリンクを書く。今の画面（実行 1 つのトレースの木）は直さずに読める。API の `Span` に `links`、`Frame` に `trace_id`、`GraphDefinition` に `own_trace` を足す（足すだけの変更）
5. 探すための属性は、頭に `graphloop.trace.unit`（グラフの名前）と、入ったときの文脈（`graphloop.context.chapter_id`・`attempt`・`round`・`revision_id`）。結果は頭の `graphloop.outcome`
6. 計画・仕上げは 1 実行が 1 回の仕事なので、実行のトレースがそのまま単位。チャット欄と要件定義のやり取りは今トレースを作っていないので、作るときに 1 回を 1 トレースにする（#376）

## 理由

- 単位を決めるのはエンジンの側の印（グラフの属性）にすると、層の向き（engine ← book）を守ったまま、本の層が単位を選べる。エンジンに「章」の話を入れない
- 子グラフの 1 回が、ちょうど「章の 1 試行」「修正項目の 1 試行」に当たる。周（書く → 検査 → 関門）は試行の中なので、なぜ不合格かが 1 つのトレースで読める
- トレース ID をチェックポイントに置けば、何日も待って再開した試行も 1 つのトレースのまま。実行 ID から作り直す方式（今の実行のトレース）は、子グラフの何回目かを数え直す必要があり、壊れやすい
- リンクは OpenTelemetry の標準で、既製の道具（Jaeger・Grafana Tempo など）が両方向にたどれる
- `spans.jsonl` の親を残すのは、移り方 5（`spans.jsonl` をやめる）までの間、画面を作り直さずに済ませるため。新しいトレースの画面（#349）は `trace_id` と `links` で組む

## ほかの案

- ノードごとに印を付ける（`Node.own_trace`）：同じ子グラフを呼ぶノードが 2 つ（実行の章の試行、修正の章を書き直す）あり、両方に付け忘れなく付ける必要がある。単位はグラフの性質なのでグラフに置く
- 章（試行をまたいだ全部）を 1 トレースにする：試行が増えるとまた長くなる。試行をまたいだ見方は、章の API と画面（#359）で出す
- トレース ID を実行 ID と段の位置（ステップ数）から決めて作る：チェックポイントに足すものはないが、作り方を変えると前の記録と合わなくなる。ID を置くほうが単純
- `spans.jsonl` でも頭の親を消す：OpenTelemetry とそろうが、今の画面の木が試行ごとにばらばらになり、#349 までの間、画面が読みにくくなる

## 結果

- `workflow/model/graph.py` の `Graph.own_trace`、`workflow/runtime/run_store.py` の `Frame.trace_id`、`workflow/runtime/runner.py`（子グラフに入るとき・再開のとき）、`workflow/tracing/tracer.py`（`new_trace`・`Span.add_link`・`links`）、`semconv.TRACE_UNIT`
- `application/phases/write/graphs.py` の `CHAPTER`、`revise/graphs.py` の `REVISION` に `own_trace=True`。文脈の属性に `revision_id` を足した（`application/app.py`）
- テスト：`tests/workflow/runtime/test_runner.py`（試行ごとに分かれる、リンクが両方向、再開で同じトレース）、`tests/workflow/tracing/test_tracer_opentelemetry.py`（OpenTelemetry では根でリンクあり）
- 設計書 [design/observability.md](../design/observability.md) の「トレースの単位」を決まりにし、未決の表から消した。[design/data.md](../design/data.md) の `spans.jsonl`

## 出典

- OpenTelemetry「Traces — Span Links」 https://opentelemetry.io/docs/concepts/signals/traces/#span-links
- OpenTelemetry Specification「Trace API — Link」 https://opentelemetry.io/docs/specs/otel/trace/api/#link
