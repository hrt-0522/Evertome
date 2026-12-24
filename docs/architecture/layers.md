# 層と依存の向き

この文書は、コードの構成の約束で、今を表す。構成を変えたら同じ PR で直す。書いてあることとコードが食い違っていたら、どちらかを直す。機能の設計は [design/](../design/overview.md)。

## 層と依存の向き

第一の分け方は基盤（生成 generation・評価 evaluation・観測 observability・配布 delivery）で、どの基盤の中もポートとアダプター（ヘキサゴナル）の 3 層 domain・application・adapters にそろえます（[ADR 0091](../adr/0091-platforms-first-layers-inside.md)。フォルダは [folders.md](folders.md)）。下の図と表の domain・application・adapters は生成の基盤（`generation/` の中）のものです。外部とのつながり（画面・保存・LLM・Web）を外側に、規則を内側に置き、依存は外から内へだけ向けます。

```mermaid
flowchart TB
    entry["entrypoints：コマンド・API・常駐・バッチ・組み立て"]
    app["generation/application：ユースケースとフェーズ"]
    dom["generation/domain：規則・ジャンルの型・ports"]
    wf["workflow：グラフを動かす仕組み"]
    adp["generation/adapters：Claude・保存・Web 取得・書き出し・通知"]
    common["common：どの層からも使う道具"]
    entry --> app
    entry -->|"組み立てでだけ"| adp
    app --> dom
    app --> wf
    adp -.->|"ports を実装"| dom
    adp -.->|"AgentExecutor・Notifier を実装"| wf
```

矢印は「import してよい向き」です。common は全員が使ってよく、何も import しません。

| 層 | 置くもの | import してよい | import してはいけない |
| --- | --- | --- | --- |
| common | 壊れない書き込み、時刻、ファイルの更新時刻、段ごとの時間（timing.py。段は OpenTelemetry のスパンにもなる。#320）など | 標準ライブラリ、OpenTelemetry の API（timing.py だけ） | ほかのすべて |
| contracts | 基盤（生成・観測・評価・配布）どうしの約束の型。今は約束 2「記録の名前と形」（telemetry.py：属性・出来事・種類の名前の一覧と spans.jsonl の 1 行の形。エンジンと観測が共有する。#502）・約束 3「評価の記録」（evaluation.py。[design/evaluation.md](../design/evaluation.md)）・約束 4「成果物を読む口」（artifacts.py。同）と約束 5「公開できる本のバージョン」（delivery.py。[design/delivery.md](../design/delivery.md)） | 標準ライブラリ、pydantic | common を含むほかのすべて（どの基盤からも import されてよい） |
| generation/domain | 本・章・決めごと台帳・修正項目・振り分け・参考文献の規則、ジャンルの設定の型、ports（Protocol） | common、pydantic | ほかのすべて |
| workflow | グラフの型、実行器、チェックポイント、待ち、実行の状態を読む reader.py、トレース（記録を作り、口 SpanSink と OpenTelemetry の API に渡す。#334・#504。名前と形は約束 2。置く・読む・集計するは observability）、ファイルの通知 | contracts、common、pydantic、OpenTelemetry の API（SDK と送り手は使わない） | domain を含むほかのすべて |
| generation/application | ユースケース、フェーズ（計画・実行・仕上げ・修正）、更新のバッチ、見回り、チャット | domain、workflow、common | adapters、entrypoints |
| generation/adapters | Claude Agent SDK、books/ のファイルの読み書き、Web の取得、Tailwind・Playwright、macOS の通知、テスト用の偽物 | domain・workflow の約束、common、外部ライブラリ | application、entrypoints |
| entrypoints | `textbook` コマンド、FastAPI、常駐、月 1 回のバッチ、adapters を差し込む組み立て（bootstrap.py）、生成と配布をつなぐ流れ（publishing.py）、配布・生成・評価をつないで公開に出ている本を採点する流れ（evaluating.py。#343）、OpenTelemetry の SDK と送り先の組み立て（telemetry.py。#334） | すべて | ― |
| delivery | 配布の基盤。中は domain（公開の先・設定・配布の記録の規則・ports）・application（置く・出す・上げる・戻す、観測に出す telemetry.py。OpenTelemetry の API だけ）・adapters（公開用リポジトリの git、成果物の置き場と配布の記録のファイル）に分ける（[design/delivery.md](../design/delivery.md)） | common、pydantic。中では adapters・application → domain | 生成（application・domain・workflow・adapters）と entrypoints。生成からも import されない |
| evaluation | 評価の基盤（外からの採点）。中は domain（物差し・口・機械と LLM の採点役・採点の 1 回）・application（採点の手順）・adapters（結果を OpenTelemetry に出す・約束 4 で章を読む・採点の記録のファイル・DuckDB で点の推移を読む）に分ける。LLM は Judge の口だけを知り、Claude につなぐのは entrypoints（#346）（[design/evaluation.md](../design/evaluation.md)、ADR 0038） | contracts、common、標準ライブラリ。adapters だけ OpenTelemetry の API。中では adapters・application → domain | 生成（application・domain・workflow・adapters）・配布・entrypoints。生成と配布からも import されない |
| observability | 観測の基盤（ADR 0091。#503）。中は domain（集計の決まり aggregation.py・仕事の単位の切り方 units.py・記録を読む口 ports.py）・application（実行 1 つの合計・集計・仕事の単位・スパン・生ログを答える runs.py）・adapters（実行のフォルダの記録のファイルを読み書きする span_files.py、DuckDB で読む duckdb_queries.py）に分ける。組み立ては entrypoints/observing.py | contracts（約束 2）、common、標準ライブラリ。中では adapters・application → domain | 生成（application・domain・workflow・adapters）・評価・配布・entrypoints。どれからも import されない（entrypoints を除く） |
| entrypoints/api | すべての入口が通る `/api/v1` の API（FastAPI のルーター、誤りは Problem Details）と画面の配信。部品（本の一覧・見回り・open_book）は外から受け取る | application、domain、workflow、common、FastAPI | adapters（bootstrap を通したものも含む） |

基盤は互いを import せず（independence の契約）、約束の型（contracts）を通して話します。2 つ以上の基盤をつなぐのは entrypoints だけです。workflow のトレースは「記録を作る」だけで、置く・読む・集計するは observability です。

この向きは `pyproject.toml` の import-linter の契約に書いてあり、`uv run lint-imports` で確かめます。CI でも動くので、向きを破った PR は落ちます。

### 迷ったときの決め方

- **外部のライブラリやサービスを呼ぶか**：呼ぶなら adapters。内側には、その呼び方を抽象化した約束（Protocol）だけを置く。内側（domain・application・workflow・common）が Claude Agent SDK・Playwright・pytailwindcss・FastAPI・uvicorn を import しないことも、import-linter の契約で検査する。OpenTelemetry は、内側は API だけを使い、SDK と送り手は entrypoints だけが使う（import-linter は外のパッケージの中までは分けられないので、tests/workflow/tracing/test_tracer_opentelemetry.py で確かめる）。
- **本のことを知っているか**：知らないなら workflow か common。知っているなら domain か application。
- **何かを決める規則か、手順か**：規則（状態の遷移、振り分けの条件、期限の判定）は domain。手順（何をどの順で呼ぶか）は application。
- **ジャンルによって変わるか**：変わるなら、コードに書かずにジャンルの設定（TOML）に書く。新しい機能が要るときだけ、設定にスイッチを足してコードを書く。
- **テストで偽物に取り替えたいか**：取り替えたいなら、その相手は adapters に置き、内側は Protocol を使う。

### フェーズどうしは互いを知らない

generation/application/phases/ の各フェーズ（requirements・plan・write・finish・revise）は、互いを import しません。フェーズの間で使うもの（決めごと台帳、修正項目、参考文献、機械の検査、共通の指示と道具）は generation/domain か generation/application の直下に置きます。この約束も import-linter の independence の契約で検査します。

フェーズの役で共通に使う部品（役の既定値 `ROLE_DEFAULTS`、出力を型で確かめてから受け取る `receives`、設計書と台帳の取り出し、検査役が書けない場所）は generation/application/agents.py に、ノードが動かしている本の場所 `paths_of` は generation/application/services.py に置きます。フェーズの中で同じ役目の関数を作り直しません。

application の直下のものはフェーズを import しません。例外は、全フェーズをつないでループを組み立てる generation/application/app.py と、要件定義の対話を作る generation/application/books.py だけです。

## 決めた理由と参考にした資料

- **名前**：Cosmic Python（Architecture Patterns with Python）の domain・service_layer・adapters・entrypoints と、AWS Prescriptive Guidance のヘキサゴナルの構成に合わせた。service_layer は、一般的な呼び名の application にした。前の案の kernel は Python ではほとんど使われない名前なのでやめた。
- **ジャンルをプラグインにしない理由**：対象は章立ての入門書だけで、ジャンルの違いはプロンプトに渡す方針と機能のオンオフで表せる。動く教材（ADR 0114）もプラグインにせず、教材のデータの形（約束 6 の案）とテンプレートで表す。成果物の形が違うもの（辞書など）を扱うと決めたときに、初めてプラグインを考える。
- **runs/ の保存を workflow に残す理由**：実行記録は workflow 自身の記憶で、標準ライブラリで書ける。外に出すと ports が増えるだけなので、DB に移すときに切り出す。

資料：

- [The Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)（Robert C. Martin）
- [Screaming Architecture](https://blog.cleancoder.com/uncle-bob/2011/09/30/Screaming-Architecture.html)（Robert C. Martin）
- [Architecture Patterns with Python, Appendix B](https://www.oreilly.com/library/view/architecture-patterns-with/9781492052197/app02.html)（Harry Percival・Bob Gregory）
- [Best practices for hexagonal architectures](https://docs.aws.amazon.com/prescriptive-guidance/latest/hexagonal-architectures/best-practices.html)（AWS Prescriptive Guidance）
- [Layers contract](https://import-linter.readthedocs.io/en/stable/contract_types/layers/)（import-linter）
- [ARCHITECTURE.md](https://matklad.github.io/2021/02/06/ARCHITECTURE.md.html)（matklad。この文書の書き方）

## 生成の設計と査読

- `generation/domain/design/` は構成・部の詳細・教材の型を定義し、検査規則がその型を参照する。保存済みの設計書と従来の Python の公開名は維持する。パッケージ内部では各定義元から読み、公開名の集約に逆向きに依存しない。
- `generation/domain/review/` は指摘の読み替え、担当別の判断、原稿と完成ページの出典規則を持つ。ファイル、グラフ、プロンプトの組み立てには依存しない。
- `generation/application/review/` は検査結果に実行と版を結び付け、既存の保存の口から周の記録・章の進捗を更新する。執筆・改稿・再計画のノードが呼び出す。HTML は引き続き `application/site/` で組み立てる。検査は原稿と完成ページを照合し、表示用の章のメモから担当を推測しない。
