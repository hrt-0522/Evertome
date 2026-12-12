# 0061. チャット欄と要件定義の 1 回のやり取りを、仕事の記録の隣に 1 トレースずつ書く

- 日付：2026-12-12
- 状態：採用（#376）

## 状況

[0057](0057-trace-per-unit-of-work.md) でトレースを仕事の単位で切ったが、チャット欄の 1 回のやり取りと要件定義の 1 回のやり取りは、エンジンの外（仕事。`application/jobs.py`、#149）で動き、トレースを作っていなかった。どこで時間と利用枠を使ったかが、ここだけ見えない。[design/observability.md](../design/observability.md) は、それぞれ 1 回を 1 トレースにすると決めていた。置き場は決めていなかった（本ごとの仕事の記録の隣か、OpenTelemetry に送るだけか）。

## 決定

1. 仕事のうち、要件定義の 1 ターン（`intake_turn`）とチャット欄の 1 ターン（`chat_turn`）を、それぞれ 1 つのトレースにする（`application/jobs.py` の `TRACED_JOBS`）。頭のスパンは `invoke_workflow <仕事の種類>`。仕事の単位の印（`graphloop.trace.unit`＝仕事の種類）と、本・仕事の ID・種類（`textbook.book.id`・`textbook.job.id`・`textbook.job.kind`）を付ける。結果は頭のスパンの状態（ok・error・取り消しは interrupted）
2. 置き場は仕事の記録の隣（`books/<本>/jobs/<仕事>/spans.jsonl`・`live.json`）。実行と同じ `Tracer` で書くので、同じスパンを OpenTelemetry にも出す。本のバージョンの記録には入れない（`jobs/` は前から記録の外）
3. 頭のスパンは「今のスパン」（`workflow/tracing` の `current_span`。Python の ContextVar）にして仕事を動かす。対話の部品（`adapters/claude/dialog.py`）は、今のスパンがあれば、その子にループのノードと同じ形のスパン（`invoke_agent <名前>`・道具の `execute_tool`・モデルの往復の `chat <モデル>`）を書く。エージェントの名前は `DialogRequest.agent_name`（`chat`・`requirements` など）
4. 見積もり（`requirements_assessment`）・設計書の書き換え（`requirements_update`）・LLM の採点（`llm_evaluation`）は、今はトレースにしない

## 理由

- 実行と同じ形・同じ道具（`Tracer`）にすると、属性の名前・トークンの数え方・既製の道具での見え方がそろう
- 置き場を仕事の記録の隣にすると、Collector（#381）がまだ常駐していない今でも記録が残る。Collector が入ったあとも、spans.jsonl をやめる移り方 5 まで、実行と同じく両方に書く
- 今のスパンを ContextVar で渡すと、対話の約束（`AgentDialog`）の形も、ドメインの型も変えずに済む。OpenTelemetry の文脈の渡し方と同じ考え方で、asyncio のタスクにもそのまま引き継がれる
- 見積もりと書き換えは 1 回の仕事が長く、チャットや要件定義のターンとは問いが違う。要るとわかったら `TRACED_JOBS` に足すだけで出せる

## ほかの案

- OpenTelemetry に送るだけ：送り先がない今は何も残らず、Mac で確かめられない
- 対話の約束（`AgentDialog`）にスパンを渡す引数を足す：ドメインの約束がトレースの型を知ることになる
- 仕事のトレースを `runs/` に置く：実行の一覧・トレースの一覧（`RunReader`）に、実行でないものが混ざる

## 結果

- トレースの画面（`/traces`）には、まだ仕事のトレースは並ばない。並べるときは、仕事の記録の隣を読む読み手を足す
- 設計書は [design/observability.md](../design/observability.md) のトレースの単位、[architecture/glossary.md](../architecture/glossary.md)。使い方（manual）は 19 節
