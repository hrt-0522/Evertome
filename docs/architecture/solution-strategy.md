# 解決の方針

この文書は、道具全体の考え方を 1 枚で表す（arc42 4 節）。今の方針と、決まっていてまだ作っていないもの（「これから」と書く）を分けて書く。方針を変える PR で一緒に直す。なぜそう決めたかは各行の ADR にある。

ほかの文書との分担：

- この文書：何を大事にし、どういう形で解くか（全体の方針）。細かい動きは書かない。
- [design/overview.md](../design/overview.md)：フェーズとエージェント、フェーズの間で受け渡すファイル、各フェーズの決めごと（実行時の振る舞い）。
- [layers.md](layers.md)・[folders.md](folders.md)・[contracts.md](contracts.md)：コードの分け方と層をまたぐ約束（構成要素）。
- 外とのつながりは [context.md](context.md)。

## 目指すもの

章立ての入門書を HTML サイトとして作り、出した後も直し続ける（[product/vision.md](../product/vision.md)）。いちばん大事なのは本の**品質と正確さ**で、時間と利用枠はそのために使う（[ADR 0003](../adr/0003-quality-first-no-model-downgrade.md)）。人は要件を渡し、判断が要るところだけに関わる。

## 全体の形

本づくりは、エージェントのループをグラフでつないだもの。どのループも「作る役 → 検査役 → 合否の関数」で回り、不合格なら指摘を返して作り直す。全体を指揮するエージェントは置かず、次に誰が動くかはグラフが決める。

```mermaid
flowchart LR
    req(["本人と要件定義<br>（対話）"]) -->|要件書| planner
    subgraph plan["計画"]
        planner["計画の役"] -->|設計書の案| planReview["計画の検査役"]
        planReview -->|"不合格：指摘"| planner
    end
    planReview -->|"合格：設計書"| writer
    subgraph write["実行（章ごと）"]
        writer["執筆の役"] -->|原稿| checkers["検査役<br>（内容・出典・コード・図）"]
        checkers --> gate{"関門<br>（関数）"}
        gate -->|"不合格：指摘"| writer
    end
    gate -->|"全章合格"| finish["仕上げ<br>（部ごとのレビュー → 仕上げの役。ループなし）"]
    finish -->|"判断の要る指摘は修正項目に"| fixer
    subgraph revise["修正（直し続ける）"]
        fixer["直す役"] -->|差分| fixCheck["検査役"]
        fixCheck --> fixGate{"関門"}
        fixGate -->|"不合格：指摘"| fixer
    end
    feedback(["本人の指摘・チャット・<br>読者・機械の検査"]) -->|修正項目| fixer
    gate -.->|"計画の誤りに気づいたとき"| planner
```

フェーズごとの細かい流れは [design/overview.md](../design/overview.md) と [design/phases/](../design/phases/requirements.md)。

## 方針

| 方針 | 中身 | 決めたところ |
| --- | --- | --- |
| 推論だけをエージェントに | 計画・執筆・検査・直し・聞き取りだけをエージェントにやらせる。次に何を動かすか、合否、進み具合の記録、差分、機械の検査、台帳への追加、形の検査はプログラムで行う。エージェントの出力は、受け取ったあと可能なかぎりプログラムで確かめる | [ADR 0014](../adr/0014-deterministic-in-code.md) |
| 流れはグラフのデータ | 流れ（ノードと辺）をデータで持ち、エンジン（graphloop、`workflow/`）が動かす。エンジンは本のことを知らない | [ADR 0008](../adr/0008-graph-engine-with-otel.md)、[design/workflow-engine.md](../design/workflow-engine.md) |
| 書き手と検査役を分ける | 別のセッション・別の指示で動かし、サブエージェントは使わない。合否はモデルに決めさせず、検査の結果から関数で決める。指摘は「誤り」と「改善」に分け、誤りだけで差し戻す | [ADR 0005](../adr/0005-separate-writer-and-reviewer-processes.md)、[0004](../adr/0004-errors-vs-improvements.md) |
| 毎回新しいセッション、引き継ぎはファイル | 役は会話を持ち越さず、本のフォルダのファイルだけで受け渡す。フェーズどうしも互いのコードを知らない | [ADR 0010](../adr/0010-fresh-session-file-handoff.md)、[0011](../adr/0011-phases-and-design-document.md) |
| ぶれてはいけないことは台帳に | 用語や決めごとは台帳に置き、毎回必ず見せる（検索で拾わせない） | [ADR 0013](../adr/0013-decision-ledger.md)、[design/decision-ledger.md](../design/decision-ledger.md) |
| ループは止めない | 利用枠は戻る時刻まで待ち、落ちたら起こし直し、上限まで不合格の章は脇に置いてほかを進める。あいまいな要件は仮定して記録する | [ADR 0015](../adr/0015-never-stop-the-loop.md)、[design/never-stop.md](../design/never-stop.md) |
| 品質のためにモデルを下げない | 役ごとにモデルを選び、利用枠が足りなくても自動で下げずに待つ | [ADR 0003](../adr/0003-quality-first-no-model-downgrade.md)、[0016](../adr/0016-model-per-role.md)、[design/models.md](../design/models.md) |
| 人はループの外から判断だけ | 人は要件定義と、本当に判断が要るもの（要確認の章・修正項目・台帳の候補）だけに関わる。機械的に片づくものは前の工程で片づける | [ADR 0001](../adr/0001-human-on-the-loop.md)、[0024](../adr/0024-finish-does-not-return-to-human.md)、[0025](../adr/0025-return-only-what-needs-a-human.md) |
| 操作は画面から | 常駐のサーバーが本ごとのループを持ち、本を作る操作はすべて画面（これからは同じ API を通るほかの入口も）から行う | [ADR 0017](../adr/0017-ui-driven-resident-server.md)、[0034](../adr/0034-one-typed-api-for-all-entrypoints.md) |
| 内側を外部から守る層 | ポートとアダプターの形。依存は外から内へだけ向け、import-linter で CI が確かめる | [ADR 0022](../adr/0022-clean-architecture-import-linter.md)、[layers.md](layers.md) |
| 分野の違いは設定に | 要件書の項目・検査役の観点・確かめる道具・出典の方針を分野の設定に置き、共通の仕組みに分野の話を混ぜない（これから：分野の設定の土台） | [ADR 0019](../adr/0019-rename-and-domain-settings.md) |
| データはファイル、本ごとに git | データベースは持たず、1 冊 1 フォルダのファイルにする。本ごとの git で区切りを記録し、非公開のリポジトリに控えを送る | [ADR 0030](../adr/0030-per-book-git-history.md)、[design/data.md](../design/data.md) |
| 規模が大きくなったときの形で考える | 今使うのが 1 人・1 台でも、それを理由に設計を省かない。標準の規約と部品（OpenTelemetry・OpenAPI など）を使う | [ADR 0009](../adr/0009-personal-use-subscription.md)、[0032](../adr/0032-roadmap-split-services.md) |

## 基盤の分け方（これから）

サーバーの側を 4 つの基盤に分ける。境目は先に型の約束で固め、まず同じリポジトリの中のモジュールとして分け、プロセスやサービスとして分けるのは最後にする（[ADR 0037](../adr/0037-otlp-and-contracts-first.md)）。

```mermaid
flowchart LR
    subgraph generation["生成の基盤（generation）"]
        engine["エンジン（graphloop）"]
        subgraph loopG["章のループ"]
            w["作る役"] --> r["検査役"] --> g{"関門"}
            g -->|不合格| w
        end
        knowledge[("本のフォルダ<br>（原稿・台帳・出典・見に行ったリンク）")]
        engine --> loopG
        loopG --> knowledge
    end
    subgraph evaluations["評価の基盤（evaluations）"]
        grader["外からの採点<br>（機械・LLM の採点役・人）"]
    end
    subgraph observability["観測の基盤"]
        collector["Collector → 日付ごとのファイル → DuckDB"]
    end
    subgraph delivery["配布の基盤（delivery）"]
        release[("成果物の置き場")] --> envs["テスト公開 → 公開（上げる・戻す）"]
    end
    generation -->|"約束 2・3：OTLP（記録・関門の判定）"| collector
    evaluations -->|"約束 4：成果物を読む API（バージョン指定）"| knowledge
    evaluations -->|"約束 3：評価の記録"| collector
    generation -->|"約束 5：公開できる本のバージョン"| release
    delivery -->|"記録（CI/CD の規約）"| collector
```

| 基盤 | 持つもの | 持たないもの | 決めたところ |
| --- | --- | --- | --- |
| 生成 | エンジン、フェーズ、作る役と関門（検査役と合否の関数）、本のフォルダ、知識（台帳・出典・見に行ったリンク）、公開できる本のバージョンを作ること | 外からの採点、公開の先へ出すこと | [ADR 0038](../adr/0038-split-gate-and-external-grading.md)、[0036](../adr/0036-knowledge-contract-inside-generation.md) |
| 観測 | 記録を集める・置く・読む仕組み（OTLP・Collector・DuckDB）。トレースを探るのは既製の道具 | 本の中身（生ログの全文は送らない） | [ADR 0037](../adr/0037-otlp-and-contracts-first.md)、[design/observability.md](../design/observability.md) |
| 評価 | 道具が良くなったかを測る外からの採点、問題のセット、物差し、採点役の確かめ | 生成のコードの import、知識の写し | [ADR 0038](../adr/0038-split-gate-and-external-grading.md)、[design/evaluation.md](../design/evaluation.md) |
| 配布 | 成果物の置き場、公開の先、出す・上げる・戻す、承認、配布の記録、トップのページ、公開用リポジトリとのつながり | ページの組み方、本のフォルダと本の git（控えも生成）、関門と採点の中身（読むだけ） | [ADR 0047](../adr/0047-split-delivery-platform.md)、[0066](../adr/0066-split-reading-room-repository.md)（トップ・望む状態・組み立ては別のリポジトリ Reading Room へ）、[design/delivery.md](../design/delivery.md) |

基盤どうしの約束は 5 つ（バージョンの印・記録の形・評価の記録・成果物を読む API・公開できる本のバージョン）。どれも型で書き、バージョンを付け、契約テストで守る。知識は別の基盤にせず、読み書きの口だけ決めて生成の中に置く（[ADR 0036](../adr/0036-knowledge-contract-inside-generation.md)）。

## 技術の選択

部分ごとに「定番のライブラリで作るならこれ／うちは自作か既製か」を並べた表は [build-vs-buy.md](build-vs-buy.md) にある。

| 部分 | 使うもの | 理由・決めたところ |
| --- | --- | --- |
| 言語 | Python 3.12 以上（`uv` で管理） | Agent SDK と同じ言語 |
| エージェントの実行 | Claude Agent SDK（`claude` を子プロセスで動かす）。本番はサブスクリプションの長期トークン | [ADR 0007](../adr/0007-move-to-agent-sdk.md)、[0031](../adr/0031-separate-app-login.md) |
| 型と約束 | Pydantic（API・構造化した出力・約束の正本） | [ADR 0034](../adr/0034-one-typed-api-for-all-entrypoints.md) |
| API と画面 | FastAPI（`/api/v1`、OpenAPI 3.1）、React と Vite の画面 | [design/api.md](../design/api.md)、[design/ui.md](../design/ui.md) |
| 記録 | OpenTelemetry の形（これから OTLP と Collector） | [ADR 0008](../adr/0008-graph-engine-with-otel.md)、[0037](../adr/0037-otlp-and-contracts-first.md) |
| 本のサイト | HTML と Tailwind、Playwright（Chromium）で画面写しとページの検査、公開は Cloudflare Pages | [ADR 0020](../adr/0020-book-site-html-tailwind.md)、[0028](../adr/0028-publish-on-cloudflare-pages.md) |
| コード例の確かめ | Claude Code の閉じ込め（Mac は Seatbelt、Linux は bubblewrap） | [ADR 0026](../adr/0026-code-verifier-in-sandbox.md) |
| 常駐 | macOS の launchd（これから Linux の systemd も） | [ADR 0017](../adr/0017-ui-driven-resident-server.md)、ロードマップ 5.1 節 |

## 品質の目標と、それを支える方針

品質の要件の文書（#180）ができたら、目標ごとの確かめ方の場面はそちらに移す。

| 目標 | 支える方針 |
| --- | --- |
| 本の正確さ | 書き手と検査役を分ける、出典を実際に開いて確かめる、コード例を閉じ込めて動かす、合否は関数で、モデルを下げない |
| 本の一貫性 | 台帳を毎回見せる、仕上げで部ごとに読んでから全体を照らす |
| 無人で最後まで進む | ループを止めない、落ちたら起こし直す、だめな章は脇に置く |
| あとから原因を追える | すべての役と道具の呼び出しをトレースに残す、生ログを消さない、本ごとの git |
| 変えやすさ | 層の向きを CI で守る、基盤の約束を型で固める、分野の違いを設定に置く |
