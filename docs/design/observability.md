# 観測（observability）

この文書は、観測の基盤の設計を表す。今あるものと、これから作るもの（「これから」と書く）を分けて書く。コードを変えた PR で一緒に直す。なぜそう決めたかは [ADR 0037](../adr/0037-otlp-and-contracts-first.md)。データのファイルの形は [data.md](data.md)、品質の指標の意味は [evaluation.md](evaluation.md)。

## ねらい

観測は、次の問いに答えるためにある。

1. 今、どの本のどのエージェントが動いていて、何を待っているか（状態）
2. この章はなぜ不合格になったか、どこで時間と利用枠を使ったか（トレース）
3. 道具は良くなっているか、悪くなっているか（品質と費用のメトリクス）
4. 設定 A と B のどちらが良いか（評価の基盤が答える。観測はその記録を受けて並べる）

## 今あるもの

- エンジン（`workflow/tracing/`）の Tracer が、終わったスパンと開いているスパンを口（`SpanSink`。`workflow/tracing/sink.py`）に渡す。置き場は観測の基盤の `SpanFileWriter`（`observability/adapters/span_files.py`）で、終わったスパンを実行ごとの `runs/<実行>/spans.jsonl` に追記し、開いているスパンを `live.json` に書く。組み立てるのは `entrypoints/observing.py` の `configure_span_files`（`evertome` のどのコマンドも最初に呼ぶ。組み立てずに記録を作ると止まる。#504）。スパンの粒度は、実行・グラフ・ノード・エージェント・LLM の 1 往復・道具・待ち。
- 同じスパンを OpenTelemetry の API にも出す（#334。移り方 2）。SDK と送り先は `entrypoints/telemetry.py` が組み立て、画面のサーバーとループのプロセス（`evertome serve`・`evertome loop`）で使う。送り先は標準の環境変数 `OTEL_EXPORTER_OTLP_ENDPOINT`（OTLP の HTTP。例：`http://127.0.0.1:4318`）で決め、なければ何も送らない。リソースは `service.name`＝`textbook-creator`・`service.version`（道具のパッケージのバージョン）・`textbook.process.role`（`server`・`loop`）。名前の一覧のバージョンは `schema_url`（約束 2 `contracts/telemetry.py` の `NAMES_VERSION`）。
  - OpenTelemetry に出したスパンには、`spans.jsonl` の ID（`graphloop.record.trace_id`・`graphloop.record.span_id`）を付ける。トレースとスパンの ID 自体は OpenTelemetry が作るので、`spans.jsonl` とは別の値になる（`spans.jsonl` を書くのをやめる移り方 5 までは、この 2 つの属性で突き合わせる）。
  - 状態：`ok` は OK、`error` は ERROR、止めた（`interrupted`）・断った（`denied`）は失敗ではないので状態を付けず、`graphloop.status` に残す。エージェントと LLM の 1 往復のスパンは CLIENT、ほかは INTERNAL。
  - 入らない形の属性（辞書など）は JSON の文字列にする。
- 名前は OpenTelemetry の生成 AI の規約（`gen_ai.*`）に合わせ、当たらないものは `graphloop.*`。名前の一覧と `spans.jsonl` の 1 行の形は約束 2（[contracts/telemetry.py](../../src/evertome/contracts/telemetry.py)、JSON Schema は `contracts/span-record.v1.schema.json`。#502）で、エンジンも観測もここだけを見る。
- 実行の一覧に出す実行ごとの合計は、全部の実行の `spans.jsonl` を DuckDB の 1 つの問い合わせで読む（`observability/adapters/duckdb_queries.py`。記録のどれかが伸びたときだけ数え直す。Python の集計と同じ答えになることをテストで確かめた。#505、[ADR 0092](../adr/0092-duckdb-reads-records-in-place.md)）。
- エンジンのメトリクスは記録せず、画面を開くたびに `spans.jsonl` を全部読んで集計する（観測の基盤の [observability/domain/aggregation.py](../../src/evertome/observability/domain/aggregation.py)。スパンを読み仕事の単位に切るのも観測の基盤。#503）。記録しているのは配布の 3 つ（`textbook.delivery.*`。#320）だけで、送り先があるときだけ OTLP で送る（`entrypoints/telemetry.py` の MeterProvider）。

足りないところは 4 つある（[ロードマップ 2.1 節](../product/roadmap/2026-12-08.md)）。標準の部品と送り方（OTLP）を使っていない、メトリクスを持たない、ログとトレースを突き合わせにくい、プロセスをまたいでトレースの文脈が引き継がれない。

## 全体の形（これから）

```mermaid
flowchart LR
    subgraph generation["生成の基盤"]
        engine["エンジン（Tracer）<br>OTel API だけを使う"]
        agents["エージェント<br>（書き手・検査役）"]
    end
    evaluations["評価の基盤"]
    server["画面のサーバー"]
    engine -->|OTLP| collector
    evaluations -->|"OTLP（評価の記録）"| collector
    server -->|"OTLP（操作・ログ）"| collector
    collector["OpenTelemetry Collector"] --> files["日付ごとのファイル<br>（OTLP の JSON Lines）"]
    collector -.->|"必要なときだけ配る"| viewer["トレースを探る道具<br>（既製）"]
    files --> duckdb["DuckDB で読む"] --> ui["画面：状態・トレース・品質と費用・評価"]
```

- 生成・評価・画面のサーバーは、どれも OTLP で Collector に送るだけ。置き場や見る道具を替えても、送る側は変わらない。
- エンジンが import してよいのは OpenTelemetry の **API** だけ。SDK と送り先は `entrypoints/` で組み立てる（層の約束は変えない）。
- エージェントとのやり取りの全文（`sessions/*.jsonl`）は送らない。大きく、本の中身そのものだから。今のように置き場所をスパンの属性（`graphloop.session_log`）に書く。

## 観測の基盤の中（これから。ADR 0091）

観測の仕事を 5 つの責任に分け、持ち主を決める。

| 責任 | 持ち主 | 置き場所 |
|---|---|---|
| 作る（計装） | 記録を出す側（エンジン・評価・配布・画面のサーバー） | エンジンは `workflow/tracing/`。OpenTelemetry の API だけを使い、名前は約束 2（`contracts/telemetry.py`。#502） |
| 集める | OpenTelemetry Collector（既製） | 設定は `infra/`（#381） |
| 置く | 観測 | Collector が日付ごとのファイルに書く。閉じた月は Parquet。それまでは `observability/adapters/` が今の `spans.jsonl`・`live.json` を書く（エンジンは口 `SpanSink` に渡すだけ。#504） |
| 探す・集計する | 観測 | `observability/application/`（問いごとの手順）と `observability/adapters/`（DuckDB で読む。#505、[ADR 0092](../adr/0092-duckdb-reads-records-in-place.md)） |
| 見せる | 画面と既製のトレースの道具 | 画面は観測の API だけを読む。スパンを自由に探すのは既製の道具 |

- 観測は「実行・グラフ・ノード・エージェント・仕事の単位」という一般の言葉で答える。章・周・関門の判定への読み替えは生成が持ち、`entrypoints/` が両方の答えを合わせる。
- 観測はエンジンを import しない。記録の形と名前は約束 2 だけで知る。
- `live.json`（今動いているスパン）は観測でなく実行の状態なので、エンジンの実行の状態の API に移す（移り方 4）。

## 約束（基盤どうしの約束 1〜3）

基盤どうしは 5 つの約束を通してしか話さない。観測に関わるのは 1〜3。4（成果物を読む API）は評価の文書、5（公開できる本のバージョン）は配布の文書（[delivery.md](delivery.md)）で決める。どれも型（Pydantic）で書き、バージョンを付け、契約テストで守る。

### 1. バージョンの印

どの記録にも、それが「何の、どのバージョンについて」かを付ける。トレースではスパンとリソースの属性、評価では評価の記録の属性になる。

| 属性 | 中身 | 今 |
|---|---|---|
| `textbook.book.id` | 本（フォルダの名前） | 実行の頭のスパンにある（#512） |
| `textbook.chapter.id`・`textbook.attempt`・`textbook.round` | 章・試行・周 | `graphloop.context.*` にある |
| `textbook.book.git_version` | その時点の本の git のバージョン（ADR 0030） | ない（時刻でしかつながらない） |
| `textbook.config.version` | 設定のバージョン（下の「設定のバージョン」） | 実行の頭のスパンと関門の評価の記録にある（#512） |
| `service.version` | 道具のバージョン（道具のリポジトリの git のバージョン） | ない |

**設定のバージョン**に含めるもの（推奨）：役ごとの指示の文面・モデル・上限（周の数など）・使えるスキルと道具・分野の設定。これらを決まった順に並べた JSON の指紋（SHA-256 の頭 12 桁）にし、元の JSON はバージョンごとに一度だけ残す。理由：評価で「どの設定が良いか」を比べるとき、結果を左右するものが 1 つでも抜けると、違う設定を同じバージョンとして比べてしまう。道具のバージョン（`service.version`）は別に持つ。コードの直しは指示の文面と別に効くため。

作り（#512、[ADR 0097](../adr/0097-config-version-fingerprint.md)）：`generation/domain/config_version.py` の `ConfigSnapshot` が指紋を決め、`generation/application/config_version.py` が今のコードと本の設定（`book.json`）から作る。中身はモデル（`resolve_models`）・指示の文面（`application` の下の `prompts`・`roles`・`agents` のモジュールのソースの指紋）・上限（試行・周・まとめて渡す数）・役ごとの道具・スキル・ターンと費用の上限（`Role.describe()`）・本ごとの動きの設定（コードの検証・自動の修正・作り物）。分野の設定はできたら足す。元の JSON は `books/.config-versions/<指紋>.json` に一度だけ書く。ループを組み立てるとき（`make_app`）に作り、エンジンの `RunnerSettings.run_attributes` で実行の頭のスパンに付け、ノードにも渡す。関門の評価の記録（`EvaluationSubject.config_version`）はそこから取る。外からの採点（公開に出ている本）は、1 冊が複数の設定で書かれうるので、今は付けない（本の git のバージョンで比べる）。

### 2. 記録の形（テレメトリー）

- 送り方は OTLP。トレース・メトリクス・ログの 3 種類。
- 名前の決まり：
  - OpenTelemetry の規約にあるもの（`gen_ai.*`・`error.type` など）はそれを使う。
  - エンジンの名前は `graphloop.*` のまま。エンジンは本のことを知らないので、本の言葉は入れない。
  - 本の言葉（本・章・試行・周・関門）は `textbook.*`。生成の基盤（application）が付ける。
- 名前の一覧（`contracts/telemetry.py` と `textbook.*` の一覧）にバージョンを付ける（`schema_url`）。名前を変えるときはバージョンを上げ、古い名前も読めるようにする。生成 AI の規約はまだ「開発中」で名前が変わりうるため。

### 3. 評価の記録

関門の判定（検査役 9 つと `gate` などの関数）も、外からの採点も、同じ形で出す。形は OpenTelemetry の出来事 `gen_ai.evaluation.result`（`gen_ai.evaluation.name`・`gen_ai.evaluation.score.value`・`gen_ai.evaluation.score.label`・`gen_ai.evaluation.explanation`）に、バージョンの印（約束 1）と `textbook.evaluator.version`（採点役のバージョン）を足したもの。採点したスパンの子として出す。詳しくは評価の文書（#191）。型は `contracts/evaluation.py`（#337。今は章の関門だけが出す）。

## トレース

### トレースの単位

トレースは仕事の単位で切る（#348、[ADR 0057](../adr/0057-trace-per-unit-of-work.md)）。実行は利用枠の待ちを挟んで何日も続き、1 実行を 1 トレースにすると数千のスパンになって、開くのも探すのも重いため。

- **エンジンの決まり**：グラフに `own_trace` を付けると、そのグラフに子グラフとして入るたびに新しいトレースを始める。トレース ID はチェックポイントの段（`Frame.trace_id`）に残し、再開しても同じトレースに続ける。エンジンは単位が何か（章・修正項目）を知らない
- **今の単位**：章の 1 試行（`chapter`。実行と、修正の「章を書き直す」の両方）と、修正項目の 1 試行（`revision`）。計画・仕上げは 1 実行が 1 回の仕事なので、実行のトレースがそのまま単位になる。実行のトレースは、単位を束ねる短いトレース（設計書を読む・次の章・記録する・まとめる）になる
- **つなぎ方**：単位の頭のスパン（`invoke_workflow chapter` など）と、それを呼んだ実行のノード（`subgraph chapter`）を、スパンのリンク（span link）で両方向につなぐ。OpenTelemetry の側では単位の頭は親のない根。`spans.jsonl` では、今の画面が木を描けるよう、頭の `parent_span_id` に呼んだノードを残し、`links` にも書く（API の `Span.links`）
- **探すための属性**：単位の頭に `graphloop.trace.unit`（グラフの名前）と、入ったときの文脈（`graphloop.context.chapter_id`・`attempt`・`round`・`revision_id`）。結果は頭の `graphloop.outcome`（合格・不合格）。役は中のエージェントのスパンの `gen_ai.agent.name`
- **画面の対話**：チャット欄の 1 回のやり取りと要件定義の 1 回のやり取り（仕事の `chat_turn`・`intake_turn`）も、それぞれ 1 トレース（#376、[ADR 0061](../adr/0061-trace-chat-and-intake-turns.md)）。頭は `invoke_workflow <仕事の種類>` で、`graphloop.trace.unit` と本・仕事の ID・種類（`textbook.book.id`・`textbook.job.id`・`textbook.job.kind`）を付ける。中はループと同じ `invoke_agent`・`execute_tool`・`chat`。置き場は仕事の記録の隣（`books/<本>/jobs/<仕事>/spans.jsonl`）で、同じスパンを OpenTelemetry にも出す。頭のスパンは `workflow/tracing` の `current_span`（ContextVar）で対話の部品に渡す

理由：画面の問い（「この章はなぜ不合格か」）の単位と、トレースの単位がそろう。既製の道具でもそのまま開ける。

- **ノードのメモ**：終わったノードのスパンに、人が読む短い説明 `graphloop.note`（日本語の文）と、その言い方の `graphloop.note_code`・差し込む値 `graphloop.note_values`（JSON の文字）を付ける。画面は code から画面の言語で言い直す（#470、[ADR 0083](../adr/0083-node-notes-keep-codes.md)）。役が書いた文をそのまま入れたメモには code を付けない

### 文脈の引き継ぎ

画面のサーバーがループのプロセスを起こすとき、トレースの文脈（W3C Trace Context の `traceparent`）を環境変数 `TRACEPARENT` で渡す。Start や修正項目の採用と、それで動いた実行がつながる。今のように実行の ID からトレースの ID を作り直すのはやめる。

### いま動いているもの

OpenTelemetry は終わったスパンしか送らない。`live.json`（開いているスパン）の役はテレメトリーではなく実行の状態なので、続きの印（`checkpoint.json` の「実行中のノード」）と一緒に、API と出来事の流れ（`/events`。[api.md](api.md)）で出す形に移す。

## メトリクス

記録して読む形にする（画面を開くたびの集計をやめる）。

| 名前 | 種類 | 単位 | 中身 | 主な属性 |
|---|---|---|---|---|
| `gen_ai.client.token.usage` | ヒストグラム | トークン | LLM の 1 往復で使ったトークン（規約） | `gen_ai.token.type`・`gen_ai.request.model`・`gen_ai.agent.name` |
| `gen_ai.client.operation.duration` | ヒストグラム | 秒 | LLM の 1 往復の時間（規約） | 同上 |
| `graphloop.cost` | カウンター | USD | エージェント 1 回の費用（SDK が返す見積もり） | `gen_ai.agent.name` |
| `graphloop.wait.duration` | ヒストグラム | 秒 | 利用枠で待った時間 | `graphloop.wait.limit_type` |
| `graphloop.node.duration` | ヒストグラム | 秒 | ノード 1 つの時間 | `graphloop.graph`・`graphloop.node`・`graphloop.outcome` |
| `textbook.gate.verdicts` | カウンター | 回 | 関門の判定の数 | 判定（合格・不合格・要確認）・不合格の理由・検査役 |
| `textbook.chapter.rounds_to_pass` | ヒストグラム | 周 | 章が合格までに使った周の数（1 なら 1 周目の合格） | `textbook.book.id`・`textbook.config.version` |
| `textbook.chapter.set_aside` | カウンター | 章 | 上限まで不合格で脇に置いた章 | 同上 |
| `textbook.loop.unplanned_down.duration` | カウンター | 秒 | 「動かしたい」本で、ループが動いておらず設計どおりの待ちでもなかった時間（[監視の目標](../operations/slo.md)） | `textbook.book.id` |
| `textbook.loop.respawn.duration` | ヒストグラム | 秒 | ループのプロセスが落ちてから、続きから動き出すまで | `textbook.book.id` |
| `textbook.run.outcomes` | カウンター | 回 | 終わった実行の数 | `graphloop.graph`・状態（完了・失敗・止めた） |
| `textbook.backup.lag` | ヒストグラム | 秒 | 本を記録してから控えのリポジトリに届くまで | `textbook.book.id` |
| `textbook.delivery.deployments` | カウンター | 回 | 出した回数（配布。#320。[delivery.md](delivery.md)） | `deployment.environment.name`・`textbook.deployment.action`・`deployment.status`・`textbook.book.id` |
| `textbook.delivery.lead_time` | ヒストグラム | 秒 | 本のバージョンを記録してから、公開に出るまで（#320） | `textbook.book.id`・`textbook.deployment.action` |
| `textbook.delivery.time_to_restore` | ヒストグラム | 秒 | 出したものを、前のものに戻し終えるまで（#320） | `deployment.environment.name`・`textbook.book.id` |
| `textbook.tool.outdated.duration` | カウンター | 秒 | main より古いコードでサーバーやループが動いていた時間 | `service.version` |

すべてにバージョンの印（約束 1）のうち `textbook.book.id`・`textbook.config.version`・`service.version` を付ける。章の ID のように値の種類が多いものはメトリクスに付けず、トレースで見る。

## ログ

Python のログにトレースの ID とスパンの ID を入れ、`loop.log` と画面のサーバーのログも OTLP で送る。ログからトレースへ、トレースからログへ飛べるようにする。

## 集め方と置き場

1. 生成・評価・画面のサーバーは、OTLP で OpenTelemetry Collector に送る。Collector は画面のサーバーと同じく常駐させる。
2. Collector は、OTLP の JSON Lines で日付ごとのファイルに書く。置き場は本のフォルダの外の 1 か所（推奨：`books/` と並べた `telemetry/<年>/<月>/<日>/`。道具の git には入れない）。置き場は設定で変えられるようにする。
3. 画面と本をまたいだ分析は、DuckDB でそのファイルを読む（取り込まない・置き場にしない・決まった SQL だけ・置き場の外は読ませない。[ADR 0092](../adr/0092-duckdb-reads-records-in-place.md)）。Collector の前は、今の `spans.jsonl` を同じ決まりで読む（#505）。DuckDB の `read_json` で OTLP の JSON をそのまま読み、問いごとのビューを作る。コミュニティの otlp 拡張は成熟度を確かめるまで頼らない。

### 残す期間（推奨）

- 観測のファイル：消さない。月ごとに圧縮する。スパンの数は 1 冊あたり数千〜数万で、生ログに比べてずっと小さい。
- `runs/` の生ログ（`sessions/*.jsonl`）：今は消さない（[data.md](data.md)。8 冊で約 4.3GB）。終わった実行の生ログは圧縮する。消す決まり（何日残すか）は、置き場を Mac の外に移す段（どこでも動く形・EC2）で、控えと一緒に決める。消すのは戻せないので、そのときに本人に確かめる。

## トレースを探る道具（推奨）

自前の画面は「本の言葉」（章・周・関門）で答えるものに絞る。スパンを自由に検索・比較するのは、OTLP を受けられる既製の道具に任せる。

**推奨**：まず Phoenix を手元で動かす。生成 AI のスパン（`gen_ai.*`）を前提にした見せ方があり、OTLP を受けられる。ライセンスは Elastic License 2.0 で、手元で使うのは問題ないが、他人にサービスとして出すことは禁じられている。配布バージョンに同梱するかは、配布の段で決める。Collector から配るだけなので、Langfuse や Jaeger にいつでも替えられる。

## 画面

画面を「データの種類」ではなく「答える問い」で分ける。画面ごとの見せ方と今の画面からの移り方は [ui.md](ui.md) にある。

| 画面 | 答える問い | 元のデータ |
|---|---|---|
| 状態 | 今どの本のどのエージェントが動いていて、何を待っているか | 実行の状態（API と /events） |
| トレース | この章はなぜ不合格になったか、どこで時間を使ったか | トレース・評価の記録・生ログ。今は `spans.jsonl` から仕事の単位を切り出して出す。本 1 冊は `GET /books/{b}/traces`（#349）、全部の本は `GET /traces`（#380。本ごとの読み手の索引を使い回し、DuckDB はまだ使わない。[ADR 0060](../adr/0060-traces-across-books.md)） |
| 品質と費用 | 良くなっているか、悪くなっているか | メトリクス。本をまたいだ日ごと・本ごとの費用は `GET /usage/daily`（#534）。今は全部の本の `runs/`・`jobs/` の `spans.jsonl` を DuckDB でその場で読み、#381 のあとは口（`DailyUsageQuery`）の向こうを Collector の日付ごとのファイルに替える（[ADR 0099](../adr/0099-daily-usage-before-collector.md)） |
| 評価 | 設定 A と B のどちらが良いか、採点役は信じられるか | 評価の基盤 |

## 移り方

どの段も、戻すときはその段の PR だけを戻せば済む大きさにする。

観測を基盤として独立させる段（ADR 0091）は、この移り方の 3・4 の前に入れる：約束 2 を型に（#502）→ 観測の基盤を立てて読み方と集計を移す（#503）→ エンジンは口に渡すだけ（#504）→ DuckDB で読む（#505）。

1. 約束 1〜3 を型で書き、名前の一覧にバージョンを付ける。契約テストを足す。
2. Tracer を OpenTelemetry の API の上の薄い口にする。SDK は `entrypoints/` で組み立てる。今の `spans.jsonl` と OTLP を**両方**書く。（#334 で済み。トレースを仕事の単位で切るのは #348 で済み）
3. Collector を常駐させ、日付ごとのファイルに書く。文脈の引き継ぎ（`TRACEPARENT`）とログを足す。
4. メトリクスを記録する。DuckDB で読む画面（状態・トレース・品質と費用）を作り、`live.json` を実行の状態の API に移す。
5. 画面を移し終えたら `spans.jsonl` と `live.json` をやめる。過去の 8 冊分は、`spans.jsonl` を OTLP の形に変えるプログラムで一度だけ移す。

## 未決事項と推奨

| 未決 | 推奨 | 決める時期 |
|---|---|---|
| トレースを探る道具 | まず Phoenix を手元で。配布バージョンの同梱は配布の段で | 移り方の 3 |
| 設定のバージョンに含めるもの | 指示・モデル・上限・スキルと道具・分野の設定。道具のバージョンは別 | 移り方の 1 |
| 生ログを消す決まり | 今は消さずに圧縮。消す日数は置き場を Mac の外に移す段で | どこでも動く形の段 |
| 本番と実験の分け方 | 評価の文書（#191）で扱う | 決まった問題での実験の前 |

## 出典

- [OpenTelemetry の生成 AI の出来事（gen_ai.evaluation.result）](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-events.md)（状態は「開発中」。2026-12-10 に確かめた）
- [OTLP File Exporter](https://opentelemetry.io/docs/specs/otel/protocol/file-exporter/)
- [Arize Phoenix](https://github.com/arize-ai/phoenix)（Elastic License 2.0）
- [ロードマップ 2.1 節](../product/roadmap/2026-12-08.md)、[ADR 0008](../adr/0008-graph-engine-with-otel.md)、[ADR 0032](../adr/0032-roadmap-split-services.md)
- 設計書の案：https://claude.ai/artifact/UN4bLCgQ6JP4R1kmuDxEbh （2026-12-10 本人了承）
- [#190](https://github.com/hrt-0522/evertome/issues/190)
