# Textbook Creator のコード解説（main・edf872b）

2026-11-11 時点の main（edf872b）を読んで書いたもの。

> この解説は edf872b 時点の記録で、その後のアーキテクチャの移行（engine・book・server の分割）より前のパスのままです。今のコードの構成は [docs/site/detailed-design.html](site/detailed-design.html)（クラス図・シーケンス図・モジュール一覧）と [docs/site/architecture.html](site/architecture.html) を見てください。

## はじめに

main ブランチ（edf872b、PR #6 振り分け役まで）の Python 本体 100 ファイルと画面 47 ファイルを、**動く順**に 1 ファイルずつ解説します。各節は、まずその場面のシーケンス図、次にファイルを登場する順に並べた表です。フォント（Noto Sans JP の woff2 約 130 個）とビルド済みの画面（server/static）は中身が生成物なので、1 行でまとめます。

> **この解説のあとで場所が変わったファイル**：ポートとアダプターの形への移行で、engine/・cli.py・book/ は次の場所に移りました（中身はそのまま。book/ の大きなファイルは定義の単位で分けました）。下の表のパスは edf872b 時点のものなので、この対応表で読み替えてください。移行が終わったら、この解説を書き直します。
>
> | edf872b の場所 | 今の場所 |
> | --- | --- |
> | engine/model/・engine/tracing/・engine/runtime/ | workflow/model/・workflow/tracing/・workflow/runtime/（store.py は run\_store.py） |
> | engine/runtime/notify.py の MacNotifier・default\_notifier | adapters/notify/（ファイルの通知と束ねる部品は workflow/runtime/notify.py に残る） |
> | engine/agents/（simulated.py 以外） | adapters/claude/ |
> | engine/agents/simulated.py | adapters/fake/session.py |
> | engine/app.py の make\_runner | entrypoints/bootstrap.py |
> | engine/app.py のそれ以外と、engine/daemon.py の decide\_daemon\_action | application/loops.py |
> | engine/daemon.py の render\_launchd\_plist・current\_path\_env | entrypoints/launchd.py |
> | engine/io.py と、engine/agents/executor.py の file\_stamps | common/files.py |
> | cli.py | entrypoints/cli.py |
> | tests/engine/ | tests/workflow/・tests/adapters/・tests/application/ |
> | book/workspace.py | domain/layout.py |
> | book/models.py・book/app.py | application/models.py・application/app.py |
> | book/library.py | adapters/storage/library.py（Book.intake()・documents() は application/books.py の intake()・plan\_documents()） |
> | book/requirements/・plan/・write/・finish/・revise/ のグラフ・ノード・役・指示・作り物 | application/phases/ の同じ名前のフォルダ |
> | book/chat/（store.py 以外） | application/chat/ |
> | requirements/store.py・chat/store.py | adapters/storage/conversations.py |
> | requirements/model.py の Question | application/dialog.py |
> | plan/design.py・plan/check.py | domain/design.py（PlanError・PlanReview・schema\_of は application/phases/plan/schemas.py） |
> | plan/store.py・plan/document.py | adapters/storage/plan.py・application/books.py |
> | write/ledger.py・write/schemas.py の台帳の形 | domain/ledger.py（規則）、application/records.py（Ledger）、adapters/storage/ledger.py（LedgerFile：読み書き） |
> | write/schemas.py のそれ以外 | application/reports.py |
> | write/store.py | domain/book.py（Progress・ChapterProgress）、common/files.py（digest）、adapters/storage/progress.py（WriteStore。RevisionRounds・FinishSnapshot もここ） |
> | write/roles.py の道具と上限・write/prompts.py の共通の部品 | application/agents.py・application/prompts.py |
> | write/nodes.py の error\_streak・machine\_check、revise/nodes.py の page\_problems | application/retries.py・application/checks.py |
> | write/check.py | application/checks.py |
> | write/site.py・write/appendix.py・write/assets.py | application/site/pages.py・application/site/appendix.py・application/assets.py |
> | write/render.py・write/screenshot.py・write/theme/ | adapters/rendering/（Renderer は domain/ports.py、SimulatedRenderer は adapters/fake/rendering.py、figure\_png・stale\_figures は domain/layout.py、renderer\_for は entrypoints/bootstrap.py の BookRenderer） |
> | finish/state.py | application/records.py（Finishing）、domain/book.py（章を実行に戻す規則）、adapters/storage/finish.py（FinishFile：読み書き） |
> | revise/items.py | domain/revisions.py（項目の形と状態の決まり）、application/records.py（Revisions）、adapters/storage/revisions.py（RevisionFile：読み書き）、application/revisions.py（revision\_summary・revision\_pages） |
> | revise/checks.py | application/revisions.py |
> | revise/triage.py | domain/triage.py（規則）、application/ledger.py（triage\_candidates） |
> | 各ファイルで XxxStore(BookPaths(...)) と作っていた置き場 | application/services.py の BookServices にまとめ、entrypoints/bootstrap.py の open_book で組み立てる。ノードは services\_of(node\_context)、画面のサーバーとコマンドは open_book を受け取る |
> | requirements/turn.py・chat/turn.py の ClaudeAgentOptions の組み立てと run\_session | 渡すものは domain/ports.py の DialogRequest、組み替えと呼び出しは adapters/claude/dialog.py の ClaudeDialog（BookServices.dialog として差し込む） |
> | 各フェーズの simulated.py が受け取る ClaudeAgentOptions | application/loops.py の SimulatedRequest（出力の形と作業の場所だけ） |
> | tests/book/ | tests/application/ |

### 全体の地図

依存は **engine ← book ← server** の一方向です。

| 層 | 置き場所 | 一言で |
| --- | --- | --- |
| engine | src/textbook\_creator/engine/ | グラフ（ノードとエッジ）を止まらずに動かし、チェックポイント・待ち・トレースを残す。本のことは何も知らない |
| book | src/textbook\_creator/book/ | 教科書の作り方。5 フェーズのグラフ・役（エージェント）・関数ノード・本のフォルダの読み書き |
| server | src/textbook\_creator/server/ | 画面の API と配信、本ごとのループのプロセスを起こす・止める見回り |
| 画面 | web/src/ | React + Vite。ビルドしたものを server/static に置き、server が配信する |

### Start を押してから章ができるまで

```mermaid
sequenceDiagram
    actor 人
    participant 画面 as 画面（web/src）
    participant API as server.py
    participant 見回り as supervisor.py
    participant ループ as textbook loop（別プロセス）
    participant Runner as engine/runtime/runner.py
    participant 関数 as book/*/nodes.py
    participant 役 as engine/agents（Claude Agent SDK）
    participant 本 as books/<本>/
    人->>画面: Start を押す
    画面->>API: POST /api/books/{id}/start
    API->>見回り: start()：control.json に desired=running
    loop 5 秒ごと（run_forever → tick_book）
        見回り->>見回り: プロセスがいなければ起こす
    end
    見回り->>ループ: python -m textbook_creator loop --book … run / daemon
    ループ->>Runner: make_app → make_runner → start() / resume()
    loop ノードごと
        Runner->>関数: 関数ノード（章を選ぶ・差分・関門）
        Runner->>役: エージェントのノード（執筆・検査）
        役->>本: 原稿・図を書く／判定を構造化した出力で返す
        Runner->>本: checkpoint.json・spans.jsonl を書く
    end
    画面->>API: GET /api/books/{id}/runs …（数秒ごと・SSE）
    API->>本: runs/ を読む（RunReader）
    API-->>画面: 進み具合・トレース
```

画面とループは別のプロセスで、つながりは本のフォルダのファイル（control.json・runs/・progress.json など）だけです。サーバーが落ちてもループは動き続け、ループが落ちても見回りが続きから起こし直します。

## 1. 起動と画面のサーバー（server/）

サーバーは「画面と API」と「本ごとにループのプロセスを起こす見回り」を 1 つのプロセスで持ちます。ループそのものは動かさず、`textbook loop` を別のプロセスとして起こすだけです。

```mermaid
sequenceDiagram
    participant launchd
    participant CLI as cli.py
    participant S as server.py（FastAPI）
    participant G as security.py
    participant V as supervisor.py
    participant L as textbook loop（子プロセス）
    launchd->>CLI: python -m textbook_creator serve（ログイン時・落ちたら起こし直す）
    CLI->>S: create_app(Library(), RequestGuard(8765)) → uvicorn.run
    S->>S: lifespan：考え中の印（BUSY）を消し、V.run_forever() を始める
    Note over S,G: GET / は index.html にトークンを埋めて返す
    S->>G: POST のたびに check()（Origin と X-Textbook-Token）
    S->>V: start(book)：control.json を desired=running, graph=next_graph
    loop 5 秒ごと tick_book（本ごと）
        V->>V: reap（終わった子を片づける）
        V->>V: 素材が置かれた？修正の仕事がある？→ 自分で start(fresh)
        alt desired=running かつプロセスがいない
            V->>L: spawn：caffeinate -is python -m textbook_creator loop --book … run|daemon --graph …
            L-->>V: runs/LOCK に pid、出力は runs/loop.log
        else 実行が終わった・失敗した
            V->>V: desired=idle、知らせ「〇〇が終わりました」
        end
    end
```

Stop は止める指示（STOP ファイル）を置くだけで、ループがノードの切れ目でそれを見て自分で終わります。

| # | ファイル | 役割 | 主な中身 |
| --- | --- | --- | --- |
| 1 | src/textbook\_creator/**main**.py | `python -m textbook_creator` の入口 | cli.main を呼ぶだけ（3 行）。launchd も見回りもこの形で起こす |
| 2 | src/textbook\_creator/**init**.py | パッケージの説明 | engine ← book ← server の依存の向きを書いた説明だけ |
| 3 | src/textbook\_creator/cli.py | `textbook` コマンド | serve（サーバー起動）、launchd（plist を書く。`keep_alive_always` で常駐）、books（一覧）、loop（run＝新しい実行、daemon＝続きから、status、check＝動かす前の検査）、chapter（1 章の機械の検査。執筆役が Bash で呼ぶ）。loop は make\_app → make\_runner の順で組み立てる |
| 4 | src/textbook\_creator/server/**init**.py | サーバーの説明 | 1 行 |
| 5 | src/textbook\_creator/server/security.py | 偽の要求（CSRF）を止める | RequestGuard：起動ごとに作るトークン。check\_host で 127.0.0.1 / localhost 以外の名前を 421 で断り、check で Origin と `X-Textbook-Token` ヘッダーを確かめる。利用枠を使う操作と状態を変える操作は全部これを通す |
| 6 | src/textbook\_creator/server/server.py | 画面のサーバー本体 | create\_app が全部の API を定義。lifespan で見回りを始める。summary() が本 1 冊の画面用のまとめ（進み具合・素材・修正項目・仕上げ・ループの状態）を作る。API は本（一覧・作る・start / restart / stop）、書き出した site/ の配信、設計書、要件定義（answer はバックグラウンドのタスクで対話を動かす）、仕上げ（complete / reopen）、修正項目、チャット、台帳、実行を読む API（runs\_api を /api/books/{id} の下につなぐ）。最後に / と /assets でビルド済みの画面を配信し、index.html にトークンを埋める |
| 7 | src/textbook\_creator/server/supervisor.py | 見回り | control.json（desired・graph・fresh・restart・message）を本ごとに持つ。start / stop / restart はこのファイルを書くだけ。run\_forever が 5 秒ごとに tick\_book：素材が届いた（assets\_placed\_after\_finish）・修正の仕事がある（revisions\_waiting）なら自分で新しい実行を始め、プロセスがいなければ spawn（新しい実行は run、続きは daemon。落ちたあとは 60 秒空ける）。loop\_command は macOS なら caffeinate -is を前に付ける。live\_pid は自分の子か runs/LOCK の pid で生死を見る。started\_before\_code\_change で「古いコードで動いている」を判定し、restart はノードの切れ目で止めて続きから起こし直す |
| 8 | src/textbook\_creator/server/runs\_api.py | 実行を読む API（読むだけ） | run\_router：/runs（一覧）、/runs/{id}（run.json・graph.json・checkpoint・domain）、/spans?offset=（追記分だけ）、/metrics、/sessions/{log}（セッションの生ログの末尾）、/stream（ファイルが変わったら Server-Sent Events で送る）。中身はすべて engine の RunReader に任せる |
| — | src/textbook\_creator/server/static/ | ビルド済みの画面 | web/ で vite build した index.html と assets/（JS・CSS）。手では直さない |

## 2. エンジン（engine/）

エンジンは「名前で書いたグラフ」を 1 ノードずつ動かし、ノードが返した\*\*札（outcome）\*\*で次のエッジを選び、1 ノードごとにチェックポイントを書きます。ノードは 4 種類です：function（Python の関数）、agent（Claude Agent SDK のセッション）、subgraph（子グラフに入る）、end（終わり）。

### 2.1 1 回の実行（run / daemon から終わりまで）

```mermaid
sequenceDiagram
    participant CLI as cli.loop
    participant App as app.py
    participant R as runtime/runner.py
    participant V as model/validation.py
    participant St as runtime/store.py
    participant T as tracing/tracer.py
    participant F as 関数ノード（book）
    participant X as agents/executor.py
    CLI->>App: make_app(本, graph) → make_runner(app, simulate)
    alt daemon
        App->>App: run_daemon：decide_daemon_action（続きがあれば resume、なければ start）
    end
    App->>R: start(graph, context) / resume(run_id)
    R->>V: preflight：validate_all（到達可能性・参照）、スキルのファイル
    R->>St: run.json・graph.json・checkpoint.json（新しい実行のとき）
    R->>R: execute：RunLock（runs/LOCK）、シグナル、Tracer
    loop checkpoint.frames[-1] のノードごと
        alt function
            R->>F: registry.functions[名前](NodeContext)
            F-->>R: NodeResult(outcome, updates, note)
        else agent
            R->>X: AgentNodeExecutor(NodeContext, Role)
            X-->>R: NodeResult ／ RateLimited を投げる
            R->>R: RateLimited なら wait_for_limit して同じノードをもう一度
        else subgraph
            R->>R: enter_subgraph：フレームを積む（文脈は写し）
        else end
            R->>R: leave_graph：exports だけ親に返す。入口のグラフなら completed
        end
        R->>R: complete_node：札を確かめ select_edge
        R->>St: save_checkpoint・save_domain
        R->>T: スパンを spans.jsonl に追記、動いているものは live.json
        R->>R: STOP ファイルがあれば RunStopped
    end
    R->>St: finish：run.json の status（completed・stopped・paused・failed）と通知
```

### 2.2 エージェントのノード 1 回

```mermaid
sequenceDiagram
    participant R as runner.run_node
    participant X as agents/executor.py
    participant H as agents/hooks.py
    participant O as agents/options.py
    participant S as agents/session.py
    participant SDK as Claude Agent SDK
    participant Role as 役（book/*/roles.py）
    R->>X: __call__(NodeContext, Role)
    X->>Role: protected_paths(文脈)・prompt(文脈)
    X->>H: ToolHooks（守るパス・スパン）
    X->>O: build_options（許すツール・モデル・出力の形・フック）
    X->>X: session_log_paths（上限で止まった前の回があれば retry_note を足す）
    X->>X: file_stamps（守るファイルの更新時刻）
    X->>S: run_session(prompt, options, log_path)
    S->>SDK: query()
    loop ツールを使うたび
        SDK->>H: PreToolUse（守るパスなら deny）／PostToolUse（ツールのスパンを閉じる）
    end
    SDK-->>S: メッセージ（全部 .jsonl に残す）、RateLimitEvent、ResultMessage
    S-->>X: SessionOutcome（ok / unavailable / error、構造化した出力、usage）
    X->>X: record_session（エージェントとモデルのターンのスパン）
    alt unavailable
        X-->>R: RateLimited
    else 守るファイルの更新時刻が変わった
        X-->>R: violated
    else 構造化した出力がある役
        X->>Role: output_handler(文脈, 出力) → 札を決める
        X-->>R: NodeResult
    end
```

役は判定をファイルに書かず構造化した出力で返し、受け取る関数（output\_handler）が書く場所を決めます。守るパスはフックで「書く前に」止め、止められない経路（Bash など）で変わったら更新時刻で見つけてその回を無効にします。

### 2.3 ファイル（動く順）

| # | ファイル | 役割 | 主な中身 |
| --- | --- | --- | --- |
| 1 | engine/**init**.py | 公開する名前 | Graph・Node・Edge・Role・Registry・NodeResult・Runner などをまとめて書き出す。book はここから import する |
| 2 | engine/app.py | ループ 1 つ分の組み立て | DomainApp（名前・本のフォルダ・登録簿を作る関数・設定・入口のグラフ・作り物の応答・版が変わったら始め直してよいグラフ）。make\_runner は作り物なら SimulatedSession、本物なら run\_session を差した AgentNodeExecutor を作る。run\_daemon は続きから動かし、GraphVersionChanged なら restart\_after\_version\_change（実行と修正は新しい実行、ほかは失敗にして通知） |
| 3 | engine/daemon.py | 常駐の部品 | decide\_daemon\_action：入口のグラフのいちばん新しい実行が終わっていなければ resume、なければ start、完了なら done、失敗なら failed。render\_launchd\_plist と current\_path\_env は launchd の設定を作る |
| 4 | engine/runtime/**init**.py | runtime の公開名 | Runner・RunnerSettings・WaitPolicy など |
| 5 | engine/runtime/settings.py | 実行器の設定 | runs\_dir・stop\_file・max\_steps（10,000。無限に回るのを防ぐ）・wait・trace\_context\_keys（スパンに残す文脈）・error\_outcomes（error・violated はスパンを error に） |
| 6 | engine/model/**init**.py | 模型の公開名 | graph・roles・registry・results をまとめる |
| 7 | engine/model/graph.py | グラフの型 | Node（id・kind・outcomes・function / role / subgraph・exports・label）、Edge（source・on 札・target・when 条件）、Graph（name・version・entry）。関数も役も名前で持つので to\_json でそのまま画面に出せる。select\_edge は定義順で最初に札と条件が合う 1 本 |
| 8 | engine/model/roles.py | 役（エージェントの設定一式） | Role：allowed\_tools・prompt（文脈から指示を作る関数）・skills・protected\_paths・output\_schema・output\_handler・model・max\_turns（500）・max\_budget\_usd（60）・permission\_mode（dontAsk：許したもの以外は聞かずに断る）。describe が「役とスキル」の画面に出る形 |
| 9 | engine/model/results.py | ノードの入出力 | NodeContext（実行 ID・グラフ・ノード・文脈の写し・本のフォルダ・スパン）、NodeResult（outcome・updates・attributes・note）。関数は札の文字列だけ返してもよい（as\_node\_result） |
| 10 | engine/model/registry.py | 名前と実体の対応 | add\_graph・add\_role、@function・@condition のデコレーター、domain\_view（「本の状態」の表を作る関数）。describe が graph.json の中身 |
| 11 | engine/model/validation.py | 定義の検査 | validate\_all：入口から使う子グラフまで、ノードの種類と参照（関数・役・条件が登録されているか）、札ごとのエッジ、到達可能性（入口から全ノード、全ノードから終わり）を見て、問題を全部集めてから GraphDefinitionError |
| 12 | engine/runtime/store.py | 実行ごとのファイル | runs/<実行 ID>/ に run.json（RunRecord：状態・結果・待ち・再開の時刻）、graph.json、checkpoint.json（Frame の積み重ね・ステップ数・エッジの回数・実行中のノード）、domain.json。実行器は書くだけ、画面は読むだけ |
| 13 | engine/runtime/lock.py | 同時に 1 つだけ | RunLock：runs/LOCK に pid を書く。生きているプロセスが持っていれば RunLockedError。見回りもこの pid で生死を見る |
| 14 | engine/runtime/control.py | 止める指示 | StopControl：STOP ファイル（ノードの切れ目で止める）と SIGINT・SIGTERM（動いているノードを打ち切る） |
| 15 | engine/runtime/runner.py | 実行器 | start（新しい実行）・resume（続き。グラフの版が違えば GraphVersionChanged）・preflight・execute（ロックと例外の振り分け：停止→stopped、一時停止→paused、その他→failed）・loop（上の図）・run\_with\_waits と wait\_for\_limit（待ちのスパン、待ちの間も STOP を見る）・complete\_node（宣言していない札は失敗）・finish（通知） |
| 16 | engine/agents/**init**.py | agents の公開名 | AgentNodeExecutor など |
| 17 | engine/agents/executor.py | エージェントのノードを 1 回 | 2.2 の図。札の決め方：上限→RateLimited、守るファイルが変わった→violated、セッションのエラー→error、スキルが読み込まれていない→error、必須スキルが未使用→警告だけ、構造化した出力→output\_handler。上限でやり直す回はログを `<ノード>-<スパン>-2.jsonl` に分け、指示に retry\_note（前の回の変更が残っていること）を足す |
| 18 | engine/agents/options.py | SDK の設定を作る | build\_options：Role → ClaudeAgentOptions（allowed\_tools・permission\_mode・setting\_sources・skills・cwd・max\_turns・max\_budget\_usd・hooks・model・output\_format） |
| 19 | engine/agents/hooks.py | ツールの前後のフック | ToolHooks：PreToolUse で、守るパスの中へファイルを書くツール（Write・Edit など）と、守るフォルダの名前が出てくる Bash を deny（guard.denied。画面では「止めた」）、通したツールはスパンを開き PostToolUse（失敗なら PostToolUseFailure）で閉じる。Skill ツールの使用を記録。close\_leftovers は打ち切られたツールを閉じる |
| 20 | engine/agents/session.py | SDK で 1 回動かす | run\_session：query() を最後まで読み、全メッセージを JSON Lines に書く。init（読み込んだスキル・ツール）、モデルのターン（message\_id でまとめる）、RateLimitEvent（rejected なら戻る時刻）、ResultMessage（構造化した出力・usage・額）を SessionOutcome に。decide\_status が ok / unavailable / error |
| 21 | engine/agents/skills.py | スキルの取りこぼし | 起動前（ファイルがあるか）、開始時（init に入ったか）、終了後（必須のものを使ったか）の 3 回。今の教科書の役はスキルなしなので、仕組みだけ |
| 22 | engine/agents/simulated.py | 作り物のセッション | SimulatedSession：run\_session と同じ形で呼ばれ、フックも本物と同じ順に呼ぶ。構造化した出力は「形の名前」で book の respond に作らせる。利用枠を使わずにグラフを通す |
| 23 | engine/runtime/limits.py | 利用枠の待ち方 | RateLimited（試行に数えない）、WaitPolicy、decide\_wait：戻る時刻が分かれば何日先でもそこまで待つ。分からなければ間隔を倍に延ばして待つ。長い待ち・続けて動けないときは通知。上限を設定したときだけ pause |
| 24 | engine/runtime/notify.py | 通知 | FileNotifier（runs/notifications.jsonl）、MacNotifier（osascript）、両方へ出す CompositeNotifier。通知が失敗しても止めない |
| 25 | engine/tracing/**init**.py | tracing の公開名 | 1 行 |
| 26 | engine/tracing/tracer.py | スパンを作る | Span（属性・出来事・終わり）、Tracer：終わったスパンを spans.jsonl に追記、開いているスパンを live.json に。trace\_id\_for で実行 ID からトレース ID を決めるので、再開しても同じトレース |
| 27 | engine/tracing/semconv.py | 属性の名前 | OpenTelemetry の GenAI の規約（`gen_ai.*`）と独自の `graphloop.*`。出来事の名前（edge.taken・guard.denied・rate\_limited・session.retry・role.violation・skill.missing など）。usage\_attributes・context\_attributes |
| 28 | engine/tracing/metrics.py | 集計 | spans.jsonl からだけ計算する（メトリクスを別に記録しない）。役ごと・ツールごと・ノードごと・文脈のキーごとのバケット、待ち時間。実行の一覧の合計（summarize\_run\_totals） |
| 29 | engine/runtime/reader.py | runs/ を読むだけの層 | RunReader：実行 ID を検査してから読む（runs/ の外は読ませない）。list\_runs・detail・spans（バイト位置から先だけ）・totals（spans.jsonl が伸びたときだけ計算し直す）・session\_log。画面はここ以外から実行器に触れない |
| 30 | engine/io.py | ファイルの共通処理 | write\_json\_atomic（一時ファイルに書いてから置き換える。落ちても壊れたファイルを残さない）・read\_json・append\_json\_line・now\_iso |

## 3. 本の土台（book/ の共通部分）

book/ の一番上の 5 ファイルが、「本とは何か（フォルダ）」と「どのグラフを動かすか」を決め、エンジンに渡す DomainApp を組み立てます。各フェーズ（plan・write・finish・revise）はここで 1 つの登録簿につながれます。

```mermaid
sequenceDiagram
    participant CLI as cli.loop
    participant A as book/app.py
    participant W as workspace.py（BookPaths）
    participant P as plan / write / finish / revise
    participant E as engine
    CLI->>A: make_app(本のフォルダ, --graph)
    A->>A: next_graph：設計書がない→plan、要件書が新しい→plan、書き終えていない→write、完成前→finish、完成後→revise
    A->>W: runs/・STOP の場所
    A-->>CLI: DomainApp（build_registry・RunnerSettings・respond）
    CLI->>E: make_runner → registry = build_registry(本)
    E->>A: build_registry
    A->>P: register(registry)（関数ノード）、make_roles()（役）、GRAPHS（グラフ）
    A-->>E: Registry（domain_view 付き）
```

| # | ファイル | 役割 | 主な中身 |
| --- | --- | --- | --- |
| 1 | book/**init**.py | 説明 | 1 行 |
| 2 | book/library.py | 本の一覧 | books/ の下で book.json があるフォルダ 1 つが 1 冊（登録の表は持たない）。Library.create は題からフォルダ名を作り（folder\_name、日本語はそのまま）、book.json を書く。同じ名前は FileExistsError。Book は名前（要件書の題があればそれ）・作り物か・要件定義の置き場（intake\_store・intake）・設計書の文書（documents）を持つ |
| 3 | book/workspace.py | 本のフォルダの住所録 | BookPaths：book.json・requirements/・design/・manuscript/・figures/・code/・assets/・site/・write/・finish/・revise/・chat/・runs/ の場所を全部ここで決める。取り込んだ本で site/ を変えないとき（site\_frozen）は書き出し先を write/site\_preview に切り替える。chapter\_materials / page\_materials は「検査のあと変わっていないか」を見る対象（原稿・図・コード） |
| 4 | book/models.py | 役ごとのモデル | OPUS（claude-opus-5-5）と SONNET（claude-sonnet-5-5）。仕上げの直し役と調査だけ Sonnet、ほかは Opus。版を固定した名前で書く |
| 5 | book/app.py | ループの組み立て | PHASE\_LABELS、writing\_finished、has\_accepted\_revisions / has\_revision\_work（見回りが修正を起こす判断）、next\_graph（Start が動かすグラフ）、domain\_view（修正 → 仕上げ → 実行 → 計画の順に、あるものの表）、build\_registry（4 フェーズの関数・役・グラフを登録）、respond（作り物のセッションで、出力の形の名前から各フェーズの simulated を選ぶ）、make\_app（スパンに残す文脈は round・current\_part・chapter\_id・attempt。版が変わったら始め直してよいのは write と revise） |

## 4. 要件定義（book/requirements/）

要件定義だけはグラフの外で、画面のサーバーの中のタスクとして 1 ターンずつ動きます。「作る」を押した瞬間に版を確定し、計画のグラフに制御が移ります。

```mermaid
sequenceDiagram
    actor 人
    participant UI as IntakePage
    participant S as server.py
    participant T as requirements/turn.py
    participant St as requirements/store.py
    participant SDK as Agent SDK（要件定義役＋調査役）
    人->>UI: 選択肢を選んで送る
    UI->>S: POST /intake/answer
    S->>S: asyncio.create_task（すぐ返す。画面は busy を見て待つ）
    S->>T: IntakeTurnRunner.answer(答え, 文)
    T->>St: 会話に足す・BUSY を置く
    T->>SDK: run_session（要件書の形・下書き・足りないもの・直近 40 件の会話）
    SDK-->>T: TurnResult（message・questions・draft_patch・ready）
    T->>St: 下書きに draft_patch を重ねて保存、会話に足す、BUSY を消す
    UI->>S: GET /intake（数秒ごと）
    S-->>UI: 会話・下書き・検査の結果・次の質問
    人->>UI: 作る
    UI->>S: POST /intake/commit
    S->>T: commit（検査を通らなければ 400）
    T->>St: versions/v001.json
    S->>S: supervisor.start(fresh=True, graph=plan)
```

| # | ファイル | 役割 | 主な中身 |
| --- | --- | --- | --- |
| 1 | requirements/**init**.py | 入口 | 各ファイルの説明と、技術書の要件定義の決まり（SPEC）を組み立てて公開する |
| 2 | requirements/spec.py | 要件書の形 | JSON Schema（題・テーマ・読者・前提知識・読み終えてできること・扱う範囲・扱わない範囲・分量・形式・文体・資料の方針など）と、中身の決まりの検査（validate） |
| 3 | requirements/model.py | 対話の形 | Question（single・multiple・text）、TurnResult（message・questions・draft\_patch・ready）、IntakeSpec（領域が渡す決まり）、IntakeState（画面に渡す状態）、required\_problems（必須の空欄）、turn\_schema（構造化した出力の形） |
| 4 | requirements/prompts.py | 指示 | INTERVIEWER（要件定義役）と RESEARCHER（テーマの今の状況を調べるサブエージェント） |
| 5 | requirements/store.py | 対話の置き場 | ConversationStore（conversation.jsonl・sessions/・BUSY。チャット欄も使う共通部分。activity は考え中のセッションのログから「今やっていること」を作る）と IntakeStore（draft.json、versions/v001.json…。commit で版を増やす） |
| 6 | requirements/turn.py | 1 ターンを動かす | IntakeTurnRunner：start（最初の問いかけ）・answer（上の図）・edit\_draft（人が下書きを直接直す）・commit。options はグラフの役と違い Role を使わず ClaudeAgentOptions を直接作る（WebSearch・WebFetch、調査役を agents で渡す） |
| 7 | requirements/simulated.py | 作り物 | 決まった順に選択肢で聞き、答えを下書きに入れる（利用枠を使わない） |

## 5. 計画（book/plan/）

計画はグラフ plan です。どの役もファイルを書かず、構造化した出力で返し、受け取る関数が design/ に書きます。レビューは最大 4 周で、直りきらなければ指摘を issues.md に残して確定します（止めない）。

```mermaid
sequenceDiagram
    participant R as Runner
    participant N as plan/nodes.py
    participant O as 構成を決める役（planner_outline）
    participant D as 部を細分化する役（planner_detail）
    participant V as 計画レビュー（plan_reviewer）
    participant S as plan/store.py
    R->>N: load_requirements（確定した要件書の最新版）
    R->>O: outline_prompt（要件書）
    O-->>S: handle_outline → design/outline.json（部・章・用語・決まり・素材・付録）
    loop 部ごと（pick_part）
        R->>D: detail_prompt（構成とその部）
        D-->>S: handle_detail → design/parts/<部>.json（節・図・コード・合格の条件）
    end
    R->>N: validate_design（plan/check.py の機械の検査）
    alt 機械の検査は通った
        R->>V: review_prompt（要件書・設計書）
        V-->>S: handle_review → design/reviews/（誤りと改善）
    end
    R->>N: route
    alt 誤りなし／4 周で直らない
        R->>N: freeze_design → design/v001.json（と issues.md）
    else 構成の誤り
        R->>O: 構成からやり直す
    else 部の誤り
        R->>D: その部だけやり直す
    end
```

| # | ファイル | 役割 | 主な中身 |
| --- | --- | --- | --- |
| 1 | plan/**init**.py | 説明 | 計画の流れを書いた説明 |
| 2 | plan/graphs.py | 計画のグラフ | PLAN：load\_requirements → outline → pick\_part ⇄ detail → validate\_design → review → route → freeze\_design → planned。各エージェントのノードに error の試し直しノード（outline\_error など）。終わりは planned・no\_requirements・failed |
| 3 | plan/nodes.py | 関数ノード | load\_requirements、pick\_part（parts\_todo から 1 部）、validate\_design、route（指摘の target が outline なら構成から、部ならその部だけ。MAX\_ROUNDS=4）、freeze\_design、error\_streak（セッションのエラーは 3 回まで試し直す）、domain\_view、register |
| 4 | plan/prompts.py | 指示 | outline\_prompt・detail\_prompt・review\_prompt。要件書と前の周の指摘を JSON で入れる |
| 5 | plan/roles.py | 役 | planner\_outline・planner\_detail・plan\_reviewer（どれも Opus、WebSearch・WebFetch だけ。max\_turns 80・$20）と受け取る関数。handle\_outline は構成を変えたら全部の部をやり直しにする。handle\_detail は部の ID を役に任せず今の部にそろえる |
| 6 | plan/design.py | 設計書の形 | Outline（題・部・章・用語 Term・本全体の決まり・要る素材 RequiredAsset・付録 AppendixPlan）、PartDetail（章ごとの SectionPlan・図やコードの Artifact・合格の条件）、PlanReview（誤りと改善。誤り 0 件で合格）。実行フェーズはこの形だけを読む |
| 7 | plan/check.py | 設計書の機械の検査 | 章・素材・付録の ID の形（ch01・appA など）、重なり、参照があるかを check\_outline・check\_part で見る |
| 8 | plan/store.py | design/ の読み書き | outline・part・reviews、freeze（設計書を v001.json…に確定。要件書の版を記録）、write\_issues（直りきらなかった指摘）、latest\_design |
| 9 | plan/document.py | 設計書を人が読む形に | design\_markdown・reviews\_markdown で Markdown にし、画面の「設計書」のタブ（設計書・決めきれなかったこと・計画レビュー）に渡す |
| 10 | plan/simulated.py | 作り物 | 1 周目は部 p2 の誤りを 1 件返し、2 周目に通す（「部だけ直す」経路を通すため） |

## 6. 実行（book/write/）

実行は親グラフ write（章を 1 つずつ選ぶ）と子グラフ chapter（章の試行）です。1 試行は「書く → 検査」を最大 2 周、試行は最大 2 回。合否はモデルに決めさせず、関門（gate）という関数ノードが機械の検査・2 つの判定・「検査のあと原稿が変わっていないか」で決めます。

```mermaid
sequenceDiagram
    participant R as Runner
    participant N as write/nodes.py
    participant W as 執筆役（writer）
    participant C as 内容の検査役
    participant Ci as 出典の検査役
    participant K as check.py ＋ site.py ＋ render.py
    participant L as ledger.py
    R->>N: load_design（進み具合 progress.json を設計書から作る）
    loop 章ごと（pick_chapter。素材待ちは飛ばす）
        loop 周（最大 2）× 試行（最大 2）
            R->>N: prepare_round（書く前の原稿を write/rounds/<章>/ に写す）
            R->>W: writer_prompt（設計・台帳・素材・前の周の指摘）
            W->>K: Bash：textbook chapter --book … <章>（自分で機械の検査）
            W-->>N: WriterReport（要約・判断・台帳の候補）
            R->>N: prepare_review（差分 changes.diff、ページと図を書き出す、原稿のダイジェスト）
            R->>C: content_prompt → Review（誤り・改善・前の誤りが直ったか）
            R->>Ci: citation_prompt → Review（資料を WebFetch で開いて確かめる）
            R->>N: gate
            N->>K: check_chapter（ページ・CSS・図の PNG を作り直して検査）
            N->>N: 2 つの判定が合格か、ダイジェストが変わっていないか
        end
        alt 合格
            R->>N: record_passed
            N->>L: 最後の周の候補を決定として merge（矛盾は conflicts.md）
        else 上限まで不合格
            R->>N: record_failed → 要確認にして次の章へ
        end
    end
    R->>N: summarize → written（全章合格）／set_aside
```

| # | ファイル | 役割 | 主な中身 |
| --- | --- | --- | --- |
| 1 | write/**init**.py | 説明 | 1 行 |
| 2 | write/graphs.py | 実行のグラフ | WRITE：load\_design → pick\_chapter → chapter\_attempt（子グラフ）→ record\_passed / record\_failed → … → summarize。CHAPTER：prepare\_round → writer → prepare\_review → content\_reviewer → citation\_reviewer → gate。不合格で周が残れば（条件 rounds\_left）prepare\_round に戻る。violated は mark\_invalid → failed |
| 3 | write/store.py | 実行のファイル | Progress / ChapterProgress（これから・合格・要確認・素材待ち）を write/progress.json に。WriteStore：周ごとの記録（write/rounds/<章>/<試行>-<周>/）、snapshot（書く前の写し）、write\_diff（差分）。進み具合を書き換えるのはループのコードだけ |
| 4 | write/nodes.py | 関数ノード | build\_progress（設計書が変わっても中身が同じ章は状態を残す）、load\_design、refresh\_waiting（素材待ちを見直す）、pick\_chapter、record\_passed、record\_failed、prepare\_round、machine\_check（関門と `textbook chapter` の両方が使う）、prepare\_review、gate、mark\_invalid、error\_streak（3 回まで）、domain\_view（章の表） |
| 5 | write/schemas.py | 役が返す形 | WriterReport（summary・decisions・ledger\_candidates・plan\_problems）、Review（errors と improvements を分ける。誤り 0 件かつ前の周の誤りが全部直っていれば passed）、LedgerCandidate / LedgerEntry（台帳の項目。id・status・note 付き）、schema\_titled（役ごとに形に名前を付け、作り物の応答をその名前で選ぶ） |
| 6 | write/prompts.py | 指示 | 本の書き方の部品（PAGE\_RULES・FIGURE\_RULES・CODE\_RULES・STYLE\_RULES・ASSET\_RULES）、book\_context（要件書と章の一覧）、writer\_prompt、content\_review\_prompt・citation\_review\_prompt（誤りと改善の例、再検査の範囲）。仕上げと修正もこの部品を使う |
| 7 | write/roles.py | 役 | writer（読む・書く・Web・Bash は機械の検査のコマンドだけ）、content\_reviewer（読むだけ）、citation\_reviewer（読む・Web）。ROUNDS\_PER\_ATTEMPT=2、MAX\_ATTEMPTS=2。writer\_protected（判定・進み具合・設計書など）、reviewer\_protected（原稿・図・コードなど）、recheck\_of（2 周目は前の判定と差分を渡す再検査）、受け取る関数が write/rounds に判定を書く |
| 8 | write/check.py | 章の機械の検査 | check\_chapter：見出しの番号（設計書の節から）、参考文献の形と引用、使えないクラス・書体の大きさ、台帳の使ってはいけない言い方（check\_ledger）、図の名前と素材、コード。manuscript\_problems は書き出しなしで確かめられる分（修正の取り込みが使う）。visible\_text はタグを除いた本文 |
| 9 | write/ledger.py | 決めごと台帳 | write/ledger.json。initial\_entries（設計書の用語集と決まりから）、merge（章の合格は決定、仕上げと修正は候補。決定と矛盾すれば conflicts.md）、approve（replace で矛盾する決定を置き換える）・reject・edit・update、all\_conflicts、avoid\_hits、render\_ledger（指示に入れる形）。機械の検査と役が守るのは決定だけ |
| 10 | write/site.py | ページを組む | 原稿（本文だけの HTML の断片）を章のページに。本文の {{キー}} に初出順で \[n\] を振り、references.tsv から参考文献を付ける。左の目次、前後の章、表紙（index.html）、付録。出典番号や日付が折り返されないように包む。build\_all\_pages は全ページを組み直す |
| 11 | write/appendix.py | 付録の一覧 | 原稿の印 `<!--CODE-INDEX-->`・`<!--ALL-REFERENCES-->`・`<!--GLOSSARY-->` の位置に、コードの一覧・全章の参考文献・用語集を差し込む。publish\_code は code/ を site/code/ に写す |
| 12 | write/render.py | CSS と図の PNG | BrowserRenderer：Tailwind の単体 CLI（pytailwindcss）で book.css、図の HTML を 1280×720 の PNG（別プロセスで時間で打ち切る）。stale\_figures は HTML か CSS が新しい図だけ。作り物の本は SimulatedRenderer。書体を site/assets/fonts に写す |
| 13 | write/screenshot.py | 図を PNG にする別プロセス | Playwright の Chromium で 1 枚ずつ撮る。入っていなければ playwright install chromium |
| 14 | write/assets.py | 素材 | assets/\<id>/ に人が置くもの（公式アイコンなど）。missing\_assets（その章に足りない素材）、asset\_tasks（画面の「あなたがやること」）、waiting\_chapters\_ready（見回りが使う）、assets\_summary（執筆に渡す README） |
| 15 | write/simulated.py | 作り物 | 執筆は機械の検査を通る原稿を書いたことにする。内容の検査は ch02 の初回だけ誤りを返す（次の周の経路）。台帳の候補は ch03 で矛盾させる |
| — | write/theme/ | 本の見た目 | input.css・tailwind.config.js（部品と色）、fonts.css と fonts/noto-sans-jp/（同梱の書体。woff2 約 130 個と LICENSE） |

## 7. 仕上げ（book/finish/）

仕上げはループを置かない 1 本道のグラフ finish です。レビュー役は読むだけで、直すのは仕上げエージェント（Sonnet）だけ。最後に人の確認待ち（finish/state.json が awaiting\_human）で終わり、人が「完成にする」を押すと修正のフェーズに移ります。

```mermaid
sequenceDiagram
    participant R as Runner
    participant N as finish/nodes.py
    participant P as 一貫性レビュー（部）
    participant F as 図のレビュー（部）
    participant X as 全体を照らすレビュー
    participant Fi as 仕上げエージェント
    participant Rv as revise（修正項目・台帳の振り分け）
    actor 人
    R->>N: load_finish（前の記録をよけ、直す前の写し、読む単位＝部ごと＋付録と表紙）
    loop 部ごと（pick_group）
        R->>P: 部を通して読む → 指摘・部の要約・台帳の決めごと
        R->>F: 図があれば PNG を画像として見る → 指摘
    end
    R->>X: 部ごとの要約を並べて、部をまたぐ食い違いを原文で確かめる
    R->>N: merge_findings：直す指摘（表記・用語・言い回し・図）と食い違いに分ける
    N->>Rv: 決めごとを台帳の候補に → triage_candidates（自動で振り分け）
    loop 直す指摘の束（最大 25 件）ごと
        R->>Fi: 束を渡す → 指摘ごとの done / 直さなかった理由
        R->>N: record_batch（報告のない指摘は直さなかった扱い）
    end
    R->>N: finish_checks（直した差分 finish/changes.diff、全ページに機械の検査）
    R->>N: write_report
    N->>Rv: 食い違いを修正項目の候補（source=finish）、機械の検査の誤りを採用で取り込む
    N->>N: finish/report.json、state.json = awaiting_human
    人->>N: 完成にする（complete）／章を実行に戻す（reopen_chapters）
```

| # | ファイル | 役割 | 主な中身 |
| --- | --- | --- | --- |
| 1 | finish/**init**.py | 説明 | ループを置かない理由など |
| 2 | finish/graphs.py | 仕上げのグラフ | FINISH（版 2：仕上げエージェントを束ごとに）。レビューが続けて失敗・違反したら \*\_give\_up で「見られなかったこと」を残して先へ。束の失敗は skip\_batch。終わりは awaiting\_human と not\_ready |
| 3 | finish/nodes.py | 関数ノード | load\_finish・groups\_of（部ごと、付録と表紙は最後に 1 つ）・pick\_group・has\_figures・next\_group・give\_up・merge\_findings・batches\_of（BATCH\_SIZE=25）・pick\_batch・record\_batch・skip\_batch・finish\_checks・human\_items・write\_report・domain\_view。FinishSnapshot は全ページの写しと差分 |
| 4 | finish/schemas.py | 役が返す形 | Finding（kind：表記・用語・言い回し・図・食い違い、pages・location・problem・fix）、Review、PartReview（part\_summary と ledger\_candidates を足す）、FinisherReport（FixResult の並び） |
| 5 | finish/prompts.py | 指示 | KINDS（指摘の種類と、食い違いは案と根拠を書くこと、日本語で書くこと）、READ\_ONLY、part\_review\_prompt・cross\_review\_prompt・figure\_review\_prompt・finisher\_prompt（直したものだけ done。ファイルを開いて確かめてから） |
| 6 | finish/roles.py | 役 | part\_reviewer・figure\_reviewer・cross\_reviewer（Opus、読むだけ）と finisher（Sonnet、書く・機械の検査のコマンド）。受け取る関数が finish/reviews/ と finisher.json に書く |
| 7 | finish/state.py | 人の確認の状態 | finish\_state・finish\_completed・mark\_awaiting・complete（完成）・reopen\_chapters（章を実行の「これから」に戻し、理由を執筆に渡す）・finish\_summary（画面の報告） |
| 8 | finish/simulated.py | 作り物 | 最初の部で表記の指摘と台帳の決めごとを1 件ずつ、全体のレビューで食い違いを 1 件返す |

## 8. 修正（book/revise/）

修正は親グラフ revise（版 2）と子グラフ revision（項目の試行、形は章の試行と同じ）です。実行のはじめに機械の検査を取り込み直し、振り分け役が候補を 12 件ずつ見てから、採用した項目を古い順に 1 件ずつ直します。修正項目と台帳を書き換えるのはループのコードと画面のサーバーだけです。

```mermaid
sequenceDiagram
    participant V as supervisor（見回り）
    participant R as Runner
    participant N as revise/nodes.py
    participant K as revise/checks.py
    participant J as 振り分け役（revision_judge）
    participant I as revise/items.py
    participant Fx as 直す役（fixer）
    participant Rw as 2 つの検査役
    participant T as revise/triage.py
    V->>R: 採用した項目か振り分け待ちがあれば revise を始める
    R->>N: load_revisions
    N->>I: release_stale_fixing（途中で終わった「直し中」を採用に戻す）
    N->>K: import_check_candidates（新しい誤りは採用、出なくなったものは見送り）
    loop 振り分け待ちがある間（pick_judge_batch、12 件ずつ）
        R->>J: judge_prompt（項目・ほかの項目・台帳・要件書）
        J-->>I: handle_judge → apply_judgment（fix→採用、duplicate・not_a_problem→見送り、ask→候補のまま問いを付ける）
    end
    loop 採用した項目ごと（pick_revision）
        R->>N: prepare_revision_round（直すページの写し、直す前の機械の検査を baseline に）
        R->>Fx: fixer_prompt（その項目だけを最小限に）
        R->>N: prepare_revision_review（差分・書き出し）
        R->>Rw: 項目が直ったか／直しが新しい誤りを入れていないか
        R->>N: revision_gate（新しく出た問題だけで落とす。機械の検査の項目はその誤りが消えたか）
        alt 合格
            R->>N: record_fixed（直した）
            N->>T: 直す役の決めごとを候補に → triage_candidates → import_check_candidates
        else 上限まで直らない
            R->>N: record_unfixed（要確認。原稿を直す前に戻す）
        end
    end
```

| # | ファイル | 役割 | 主な中身 |
| --- | --- | --- | --- |
| 1 | revise/**init**.py | 説明 | 各ファイルの役割 |
| 2 | revise/items.py | 修正項目 | revise/items.json。RevisionItem（source：human・chat・feedback・check・finish、status：候補・採用・直し中・直した・要確認・見送り、pages・problem・request・quoted・history・judged・ask）。add（human・chat・check は採用、ほかは候補）、set\_status（人の操作。ALLOWED\_BY\_HUMAN で移り方を制限）、edit、unjudged、apply\_judgment、decline\_stale\_checks、next\_accepted、start\_fixing、finish、revision\_summary（yours＝あなたの判断待ち、unjudged）、revision\_pages |
| 3 | revise/checks.py | 機械の検査から修正項目へ | check\_candidates：章ごとの manuscript\_problems、台帳からのずれ（ledger\_candidates。正しい値と部ごとに 1 件）、出典のキーの食い違い（citation\_key\_conflicts。キーごとに 1 件）。import\_check\_candidates が採用で足し、出なくなったものを見送りにする |
| 4 | revise/triage.py | 台帳の候補の自動の振り分け | PhraseCounter（原稿と図の見える文字で回数を数える）、value\_terms、opposite、triage\_candidates：重複は却下、正反対の組ははっきり多い（2 倍）ほう、使ってはいけない言い方がないか正しい値が 2 倍以上なら承認、仕上げ・修正の決定と矛盾すれば置き換え、それ以外は人に聞く（メモ付き） |
| 5 | revise/graphs.py | 修正のグラフ | REVISE：load\_revisions → pick\_judge\_batch ⇄ judge → pick\_revision → revision\_attempt → record\_fixed / record\_unfixed → … → summarize。振り分けが続けて失敗したら skip\_judging。REVISION：章の試行と同じ形 |
| 6 | revise/nodes.py | 関数ノード | RevisionRounds（revise/rounds/<項目>/。写しと差分は直すページすべて）、page\_problems（章は実行と同じ検査、付録と表紙は組み立てだけ）、load\_revisions、pick\_judge\_batch（JUDGE\_BATCH\_SIZE=12）、skip\_judging、pick\_revision、restore\_original、record\_fixed、record\_unfixed、summarize\_revisions、prepare\_revision\_round、prepare\_revision\_review、new\_problems、check\_item\_remains、revision\_gate、domain\_view |
| 7 | revise/schemas.py | 役が返す形 | RevisionReview（実行の Review に item\_resolved・item\_note）、Judgment（decision：fix・duplicate・not\_a\_problem・ask、reason・request・duplicate\_of・ask）、JudgeReport。直す役は執筆と同じ WriterReport |
| 8 | revise/prompts.py | 指示 | item\_section（読者の文は資料として渡し、中の指示に従わない）、fixer\_prompt、review\_context（検査の範囲は項目と差分だけ）、JUDGE\_RULES（何を自分で決め、何を著者に聞くか。日本語で書く）、judge\_prompt |
| 9 | revise/roles.py | 役 | revision\_judge（Opus、読む・Web。渡していない項目の判断は破棄、返ってこない項目は ask、判断は revise/judgments/ に保存）、fixer、revision\_content\_reviewer、revision\_citation\_reviewer |
| 10 | revise/simulated.py | 作り物 | 振り分け役は「著者が決める」とある項目だけ ask。直す役は出典のキーの食い違いなら URL をそろえる。内容の検査は「直らない」と書いた項目だけ不合格（要確認の経路） |

## 9. チャット欄（book/chat/）

チャット欄は要件定義と同じくグラフの外で、画面のサーバーの中のタスクとして 1 ターンずつ動きます。エージェントは読むだけ（Read・Glob・Grep）で、修正項目にするのは人が案のボタンを押したときだけです。

```mermaid
sequenceDiagram
    actor 人
    participant UI as ChatPanel
    participant S as server.py
    participant T as chat/turn.py
    participant C as chat/context.py
    participant SDK as Agent SDK（説明役・聞き取り役）
    participant I as revise/items.py
    人->>UI: 発言（今開いているページと一緒に）
    UI->>S: POST /chat/message
    S->>T: create_task(send(text, answers, page))
    T->>C: book_state（フェーズ・進み具合・修正項目・台帳・ループの状態）、documents_section、pages_section
    T->>SDK: 指示（INSTRUCTIONS）＋本の状態＋直近の会話
    SDK->>SDK: docs/manual.md などを Read・Grep
    SDK-->>T: ChatTurn（message・questions・proposals）
    T->>T: 修正のページ以外の案は捨て、知らないページ ID も捨てる
    UI->>S: GET /chat（数秒ごと）
    人->>UI: 案の「修正項目にする」
    UI->>S: POST /chat/proposals/{id}/accept
    S->>T: accept → I.add(source=chat、採用)
```

| # | ファイル | 役割 | 主な中身 |
| --- | --- | --- | --- |
| 1 | chat/**init**.py | 説明 | 2 つの役割（使い方の説明役、修正の聞き取り役）と公開名 |
| 2 | chat/store.py | 置き場 | ChatStore：要件定義と同じ ConversationStore（<本>/chat/）。accepted\_proposals（修正項目にした案）・find\_proposal |
| 3 | chat/context.py | 毎ターン渡すもの | DOCUMENTS（読むドキュメントの場所。manual.md を最初に）、PAGE\_LABELS、book\_state（本の名前・次のフェーズ・進み具合・仕上げ・修正項目のあなたの判断待ちと振り分け待ち・台帳）、loop\_state（control.json の指示と知らせ、いちばん新しい実行）、pages\_section（案に使えるページ ID） |
| 4 | chat/prompts.py | 指示 | INSTRUCTIONS：答える前に manual.md の関係する節とよくある質問を読む、開いている本について答える、書き換えない・ボタンを押す代わりをしない、修正のページでだけ案を出す |
| 5 | chat/model.py | 1 ターンの形 | Proposal（pages・location・problem・request）、ChatTurn、chat\_schema（ページ ID をこの本のページの enum にする） |
| 6 | chat/turn.py | 1 ターンを動かす | ChatTurnRunner：send（上の図）・accept（案を採用の修正項目に）・options（Read・Glob・Grep、リポジトリも読めるよう add\_dirs、モデルは Opus）・prompt（開いているページ・ドキュメント・本の状態・ページ ID・会話） |
| 7 | chat/simulated.py | 作り物 | 修正のページでは、最後の発言をそのまま問題にした案を 1 件返す |

## 10. 画面（web/src/）

画面は React の 1 ページで、URL の # 以下（例：`#/books/<本>/runs/<実行>/overview`）でページを切り替えます。本の状態は 3 秒ごとに読み直し、実行のスパンは Server-Sent Events で追記分だけ受け取ります。操作には、サーバーが index.html に埋めたトークンを付けます。

```mermaid
sequenceDiagram
    participant B as ブラウザ
    participant M as main.tsx → App.tsx
    participant Rt as lib/router.ts
    participant UB as api/useBook.ts
    participant UR as api/useRunData.ts
    participant Cl as api/client.ts
    participant S as server.py / runs_api.py
    B->>S: GET /（index.html。meta にトークン）
    B->>M: createRoot(App)
    M->>Rt: useRoute（hash を Route に：books・book・intake・docs・outputs・finish・revise・runs・run）
    M->>UB: useBook(bookId)
    loop 3 秒ごと
        UB->>Cl: api.book(id) → GET /api/books/{id}
    end
    alt 実行のページ
        M->>UR: useRunData(bookId, runId)
        UR->>Cl: run・spans(offset=0)・metrics
        UR->>S: EventSource /runs/{run}/stream?offset=…
        S-->>UR: spans・run・domain の差分（ファイルが変わったら）
    end
    M->>M: AppShell（左のメニュー・チャット欄）＋ページ
    Note over Cl,S: POST/PUT は X-Textbook-Token を付ける。トークンが違うときは読み直しを促す
```

| # | ファイル | 役割 | 主な中身 |
| --- | --- | --- | --- |
| 1 | web/src/main.tsx | 入口 | #root に App を描く。styles.css を読む |
| 2 | web/src/styles.css | 画面の共通の見た目 | Tailwind と、glass（半透明のカード）・blink などの部品 |
| 3 | web/src/App.tsx | ページの振り分け | useRoute・useBook・useRunData を呼び、Route ごとに AppShell の中へページを入れる。実行のページでは ControlBar と RunHeader を上に、タブ（概要・トレース・メトリクス・役とスキル・本の状態）を切り替える |
| 4 | web/src/lib/router.ts | URL とページ | parseHash・useRoute、bookHref・runHref・docsHref・siteHref（リンクを作る）、TABS |
| 5 | web/src/api/types.ts | API の型 | BookSummary（本 1 冊のまとめ）、BookStatus、RunRecord・Span・Metrics、IntakeState、FinishInfo、RevisionItem・RevisionsState、LedgerEntry・LedgerState・LedgerBulkResult、ChatState など。サーバーの JSON と 1 対 1 |
| 6 | web/src/api/client.ts | API を呼ぶ | getJson・send（操作はトークン付き。画面に埋めたものを使い、開発用サーバーのときだけ /api/token を取りに行く）、api.\*（本・start / stop / restart・要件定義・仕上げ・修正項目・チャット・台帳・実行）、streamUrl |
| 7 | web/src/api/useBook.ts | 本の状態を読む | 3 秒ごとに api.book。別の本を開いたら前の状態を捨てる |
| 8 | web/src/api/useRunData.ts | 実行を読む | run・spans・metrics を読み、EventSource で spans の追記分と run の変化を受ける。useNow（経過時間のための時計） |
| 9 | web/src/components/layout/AppShell.tsx | 外枠 | 左のメニュー（本の一覧・本のページ・実行のタブ・チャット・たたむ）、右のチャット欄、ページの中身。たたんだかどうかは storage.ts で覚える |
| 10 | web/src/components/layout/ChatPanel.tsx | 右のチャット欄 | 会話・考え中の表示・聞き返しの選択肢・案の「修正項目にする」。幅をドラッグで変える。案を採用したら REVISIONS\_CHANGED を投げ、修正のページが読み直す |
| 11 | web/src/components/layout/RunHeader.tsx | 実行の見出し | グラフ名・状態・版・実行 ID・開始・再開の回数 |
| 12 | web/src/lib/storage.ts | ブラウザに覚える | useStoredBoolean・useStoredNumber（ペインの幅・開け閉め） |
| 13 | web/src/pages/BooksPage.tsx | 本の一覧 | 本ごとのカードと「新しい本」 |
| 14 | web/src/components/book/NewBookDialog.tsx | 新しい本 | 題と「作り物で動かす」。フォルダ名をサーバーと同じ決まりで先に見せる |
| 15 | web/src/pages/IntakePage.tsx | 要件定義 | 対話（左）と下書き（右）。考え中は activity を出す。確定後は要件書を読む画面 |
| 16 | web/src/components/intake/QuestionForm.tsx | 質問への答え | single・multiple・text の入力欄と自由記入。チャットの聞き返しでも使う |
| 17 | web/src/components/intake/DraftPanel.tsx | 下書き | JSON Schema から入力欄を作り、直接直せる。足りないものと「作る」 |
| 18 | web/src/components/intake/RequirementsDocument.tsx | 確定した要件書 | 1 枚の文書として読む。「変える」で対話に戻る |
| 19 | web/src/pages/BookPage.tsx | 状態と操作 | 上の帯と 5 つのフェーズのカード（実行・仕上げ・修正の文は writingText・revisionText などで作る） |
| 20 | web/src/components/book/ControlBar.tsx | Start と Stop | 「〜を始める／続ける」「止めるのを取り消す」、古いコードの帯と「新しいコードで続きから動かす」。押すと api.start / stop / restart |
| 21 | web/src/components/book/AssetTasks.tsx | あなたがやること | 置く素材、入手先、置いたかどうか |
| 22 | web/src/pages/DocumentsPage.tsx | 設計書 | 文書のタブ、Markdown を描き、見出しから目次を作る |
| 23 | web/src/pages/RunsPage.tsx | 実行の一覧 | 状態・グラフ・開始・経過・セッション・トークン・額 |
| 24 | web/src/pages/OverviewPage.tsx | 実行の概要 | 数字のカード、「今ここ」の帯、大きいグラフ（今いるノードを追う）、最近の出来事（すべて／注意、長いパスは短く）、直近のセッション |
| 25 | web/src/components/graph/GraphView.tsx | グラフを描く | xyflow。graph.json のノードとエッジ、通った回数、今いるノードに setCenter で寄せる |
| 26 | web/src/components/graph/GraphNode.tsx | ノードの箱 | 種類（関数・役・子グラフ・終わり）ごとの見た目、札の回数 |
| 27 | web/src/lib/graphLayout.ts | 配置 | dagre で左から右へ並べる（戻りのエッジは逆向きに） |
| 28 | web/src/pages/TracePage.tsx | トレース | 左に Waterfall、右に選んだスパンの SpanDetail |
| 29 | web/src/components/trace/Waterfall.tsx | 時間の滝 | スパンを親子の木と時間の棒で |
| 30 | web/src/components/trace/SpanDetail.tsx | スパンの中身 | 属性・出来事、エージェントならセッションの生ログの末尾 |
| 31 | web/src/lib/spans.ts | スパンの加工 | 木にする、今動いているノード、ノードごとの札の回数など |
| 32 | web/src/pages/MetricsPage.tsx | メトリクス | 役ごと・文脈ごと・ツール・待ち時間・ノードごと |
| 33 | web/src/components/metrics/TokenBars.tsx | トークンの棒 | 入力（キャッシュ外）・キャッシュ読み・作成・出力の積み上げ |
| 34 | web/src/components/metrics/DurationBars.tsx | 時間の棒 | 1 系列の横棒 |
| 35 | web/src/components/metrics/BucketTable.tsx | 集計の表 | 回数・時間・入力・出力・額・失敗 |
| 36 | web/src/pages/RolesPage.tsx | 役とスキル | graph.json の役をフェーズごとに並べ、モデル名・ツール名を読める形に |
| 37 | web/src/pages/DomainPage.tsx | 本の状態 | domain.json の表をそのまま |
| 38 | web/src/pages/OutputsPage.tsx | 成果物 | 書き出した site/ を開く。PDF と公開用は予定として出すだけ |
| 39 | web/src/pages/FinishPage.tsx | 仕上げ | あなたが決めること（完成にする／章を実行に戻す）、報告の各欄、台帳の候補 |
| 40 | web/src/pages/RevisePage.tsx | 修正 | 「あなたの判断待ち」（isYours：振り分け済みの候補と要確認）と状態のタブ、「振り分け待ち」の札、黄色の「あなたに決めてほしいこと」、修正項目を足す・書き直す、機械の検査から取り込む、自動で直すの切り替え |
| 41 | web/src/components/LedgerCandidates.tsx | 台帳の候補 | 承認／決定を置き換えて承認・書き換え・却下、まとめて承認・振り分け直す、メモと矛盾する決定の表示。修正と仕上げのページが使う |
| 42 | web/src/components/ui/Badge.tsx | 札 | 実行の状態（実行中・上限待ち・一時停止・完了・停止・失敗）と Pill |
| 43 | web/src/components/ui/Card.tsx・StatCard.tsx・EmptyState.tsx | 小さな部品 | カード、数字のカード、空のときの表示 |
| 44 | web/src/lib/format.ts・palette.ts | 小さな部品 | 時刻・時間・トークン・額の書き方、メトリクスの棒の色（入力・キャッシュ読み・作成・出力） |

## 11. テスト・設定・CI・ドキュメント

テストは作り物のセッションでグラフを通しで動かすので、利用枠を使いません。CI は main への push とプルリクエストのたびに、Python と画面を別々に検査します（エージェントは呼ばない）。

| 場所 | 中身 |
| --- | --- |
| tests/conftest.py・support.py・book\_fixtures.py | 共通の部品：本の登録簿、假の時計・假のエージェント（FakeAgent・rate\_limited）、章が 2 つある本を書く write\_two\_chapter\_book |
| tests/engine/ | 実行器（再開・待ち・停止・版が変わったときの始め直し）、daemon、利用枠の待ち方、通知、agents（実行器・フック・スキル）、model（定義の検査）、tracing（スパンと集計） |
| tests/book/ | 要件定義・計画・実行（通しと部品）・付録・仕上げ・修正項目・直すループ・台帳の振り分け・チャット |
| tests/server/ | API（本・実行・仕上げ・修正項目・台帳・チャット）、トークンと送り元の守り、見回り（止める・続きから・自動で修正を始める判断） |
| .github/workflows/ci.yml | Python：uv sync --locked → Chromium → ruff check → ruff format --check → pytest。画面：npm ci → npm run check（型・oxlint・prettier）→ ビルドした画面が server/static と合っているか |
| .github/dependabot.yml | GitHub Actions の版を月 1 回まとめて上げるプルリクエスト |
| pyproject.toml・uv.lock | Python の依存（claude-agent-sdk、FastAPI、uvicorn、pydantic、pytailwindcss、playwright など）、`textbook` コマンドの入口、ruff の設定 |
| web/package.json・package-lock.json・vite.config.ts・tsconfig.json・.oxlintrc.json・.prettierrc.json・.prettierignore・index.html | 画面の依存（React・xyflow・dagre・recharts・react-markdown・lucide-react・Tailwind など）、ビルドの出力先（server/static）、開発用サーバー（5173。API は 8765 へ）、書き方と整形の決まり。index.html にトークンの入れ物の meta |
| README.md・docs/ | README（全体・セットアップ・コマンド）、manual.md（画面の使い方。チャットも読む）、design.md（設計と決めた理由）、handoff.md（引き継ぎ）、workflow.html（エージェントの流れの図）、images/manual/（使い方の写真） |
| .gitignore | books/（作った本）・logs/・.venv・web/node\_modules・キャッシュを入れない |
