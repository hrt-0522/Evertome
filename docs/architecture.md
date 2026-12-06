# アーキテクチャ

この文書は、コードの構成（層・依存の向き・どこに何を置くか）の約束です。新しくコードを書く前、置き場所に迷ったときに読みます。機能の設計（フェーズ・受け渡すもの・決めごと台帳）は [design.md](design.md)、クラス図・シーケンス図・モジュールの一覧は [site/detailed-design.html](site/detailed-design.html) にあります。

構成を変えたら、この文書も同じ PR で直します。書いてあることとコードが食い違っていたら、どちらかを直します。

## 1. 製品のテーマ

**章立ての入門書を HTML サイトとして作り、読者のフィードバックと参考文献の確かめ直しを月 1 回まとめて取り込み、更新し続けるツール。**

紙の本にはできない「出した後も正しいままでいること」が、この製品の価値です。

| 項目 | 決めたこと |
| --- | --- |
| 水準 | 製品として出せるアーキテクチャにする。今使うのが自分だけでも、それを理由に手を抜かない |
| 対象 | 章立ての入門書（技術書・資格試験・投資・競馬など）。ジャンルの違いは設定で吸収する |
| 出す形 | HTML サイト |
| 更新の入口 | あなたの指示・チャット（その都度）、読者のフィードバックと参考文献の確かめ直し（月 1 回のバッチ） |
| 人の関わり方 | 機械的に直せるものは自動で直す。人に出すのは、本当にレビューが要るものと決めきれないものだけ |
| やらないこと | 問題集・辞書・動く教材のように成果物の形が違うもの。PDF・電子書籍 |

## 2. 層と依存の向き

ポートとアダプター（ヘキサゴナル）の形にします。外部とのつながり（画面・保存・LLM・Web）を外側に、規則を内側に置き、依存は外から内へだけ向けます。

```mermaid
flowchart TB
    entry["entrypoints：コマンド・API・常駐・バッチ・組み立て"]
    app["application：ユースケースとフェーズ"]
    dom["domain：規則・ジャンルの型・ports"]
    wf["workflow：グラフを動かす仕組み"]
    adp["adapters：Claude・保存・Web 取得・書き出し・通知"]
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
| common | 壊れない書き込み、時刻、ファイルの更新時刻など（標準ライブラリだけ） | 標準ライブラリ | ほかのすべて |
| domain | 本・章・決めごと台帳・修正項目・振り分け・参考文献の規則、ジャンルの設定の型、ports（Protocol） | common、pydantic | ほかのすべて |
| workflow | グラフの型、実行器、チェックポイント、待ち、トレース、ファイルの通知 | common、pydantic、OpenTelemetry の API | domain を含むほかのすべて |
| application | ユースケース、フェーズ（計画・実行・仕上げ・修正）、更新のバッチ、見回り、チャット | domain、workflow、common | adapters、entrypoints |
| adapters | Claude Agent SDK、books/ のファイルの読み書き、Web の取得、Tailwind・Playwright、macOS の通知、テスト用の偽物 | domain・workflow の約束、common、外部ライブラリ | application、entrypoints |
| entrypoints | `textbook` コマンド、FastAPI、常駐、月 1 回のバッチ、adapters を差し込む組み立て（bootstrap.py） | すべて | ― |
| entrypoints/api | 画面の API（FastAPI のルーター）と画面の配信。部品（本の一覧・見回り・open_book）は外から受け取る | application、domain、workflow、common、FastAPI | adapters（bootstrap を通したものも含む） |

この向きは `pyproject.toml` の import-linter の契約に書いてあり、`uv run lint-imports` で確かめます。CI でも動くので、向きを破った PR は落ちます。

### 2.1 迷ったときの決め方

- **外部のライブラリやサービスを呼ぶか**：呼ぶなら adapters。内側には、その呼び方を抽象化した約束（Protocol）だけを置く。内側（domain・application・workflow・common）が Claude Agent SDK・Playwright・pytailwindcss・FastAPI・uvicorn を import しないことも、import-linter の契約で検査する。
- **本のことを知っているか**：知らないなら workflow か common。知っているなら domain か application。
- **何かを決める規則か、手順か**：規則（状態の遷移、振り分けの条件、期限の判定）は domain。手順（何をどの順で呼ぶか）は application。
- **ジャンルによって変わるか**：変わるなら、コードに書かずにジャンルの設定（TOML）に書く。新しい機能が要るときだけ、設定にスイッチを足してコードを書く。
- **テストで偽物に取り替えたいか**：取り替えたいなら、その相手は adapters に置き、内側は Protocol を使う。

### 2.2 フェーズどうしは互いを知らない

application/phases/ の各フェーズ（requirements・plan・write・finish・revise）は、互いを import しません。フェーズの間で使うもの（決めごと台帳、修正項目、参考文献、機械の検査、共通の指示と道具）は domain か application の直下に置きます。この約束も import-linter の independence の契約で検査します。

application の直下のものはフェーズを import しません。例外は、全フェーズをつないでループを組み立てる application/app.py と、要件定義の対話を作る application/books.py だけです。

## 3. 移行の進み具合

今のコードは、上の形へ移している途中です。PR を分けて進めます。

| PR | 中身 | 状態 |
| --- | --- | --- |
| 1（#8） | import-linter を入れ、今の層の向きを CI で検査する | 済み |
| 2（#9） | engine を workflow・adapters・application・common・entrypoints に分ける | 済み |
| 3a（#11） | book を移す：規則を domain に、ファイルの読み書きと書き出しを adapters/storage・adapters/rendering に、フェーズを application/phases に。中身は変えず、フェーズどうしの import をなくす | 済み |
| 3b（#12） | 保存と書き出しの差し込み：約束を domain/ports.py に置き、entrypoints/bootstrap.py の open_book が組み立てた BookServices を外から渡す（ノードには workflow の NodeContext.services から。2026-11-12 決定）。台帳・修正項目・仕上げの状態のクラスから規則を domain に取り出す | 済み |
| 3c（#13） | エージェントとの対話の差し込み：チャットと要件定義は domain/ports.py の AgentDialog（自前の DialogRequest）を通して動かし、ClaudeAgentOptions への組み替えは adapters/claude/dialog.py に置く。作り物の役には SimulatedRequest を渡す。外部のパッケージも見る契約を足す | 済み |
| 4a | 見回り（Supervisor）を application/supervisor.py に移す。プロセスの起動・生存の確認・コードの更新時刻は adapters/process（約束は LoopLauncher）に、本（Book）は domain/book.py に、本の一覧の約束は BookCatalog にする。entrypoints/bootstrap.py の make_supervisor で組み立てる | 済み（#18） |
| 4b | server を entrypoints/api のルーター（books・intake・finish・revisions・chat・ledger・runs）に分け、画面に返す形と手順（台帳の承認と取り込み、修正項目の追加と書き換えなど）を application の関数に移す。server/ をなくし、画面の API が adapters を直接使わないことも契約にする | この PR |
| 5 | ジャンルの設定（GenreProfile と genres/tech_book.toml）。books/ の形に版を付ける | まだ |
| 6 | 更新のバッチ（参考文献の写しと確かめ直し、フィードバックの回収、entrypoints/batch.py） | まだ |

### 3.1 今のフォルダ

```text
src/textbook_creator/
├── domain/         layout.py（本のフォルダの置き場所）・design.py・book.py（本と章の進み具合）・
│                   publishing.py（公開の規則：公開用の名前・ブランチ・URL）・versioning.py（版の記録の規則。#86）・
│                   agent_login.py（アプリ専用のログインの状態と、切れる時期の目安）・
│                   ledger.py・revisions.py・triage.py・ports.py（保存・書き出し・対話・本の一覧・
│                   ループのプロセスの約束）
├── workflow/       グラフを止まらずに動かし、記録を残す（旧 engine）
├── application/    phases/（requirements・plan・write・finish・revise）・chat/・site/・app.py・
│                   supervisor.py（ループの見回り）・loops.py・services.py（差し込むものの一式）・records.py（台帳・修正項目・仕上げの
│                   状態の操作）・books.py・checks.py・ledger.py・revisions.py・assets.py・
│                   agents.py・prompts.py・reports.py・retries.py・dialog.py・models.py・
│                   publishing.py（本のサイトの公開の手順。#74）・versioning.py（区切りで本の版を記録する。#86）
│                   new_book.py（本を作り、公開用の名前と控えのリポジトリまで用意する。#100）
├── adapters/       claude/（Agent SDK のセッション・フック・アプリ専用のログイン）・storage/（状態のファイル・本の一覧）・rendering/（Tailwind・Playwright・
│                   テーマ）・process/（ループのプロセスを起こす）・fake/（作り物のセッションと
│                   書き出し）・notify/・publish/（本のサイトを公開用リポジトリに git で置く。#74）・
│                   documents/（人が渡した文書を読める形にする：PDF の文字起こし。#71）・
                  versioning/（本の版を本のフォルダの git で記録し、控えに送る。#86。
                  控えのリポジトリを gh で作る。#100）
├── common/         files.py
└── entrypoints/    api/（画面のサーバー：app.py・deps.py・jobs.py・security.py・routers/・static/）・
                    cli.py・launchd.py・bootstrap.py（open_book：本 1 冊ぶんの置き場・書き出し・対話の口、
                    make_supervisor：見回りを組み立てる）
```

### 3.2 移行中だけ認めている例外

- **tests は型を検査していない**：pyright（CI で動く。`[tool.pyright]` は pyproject.toml）は src だけを見る。adapters の実装が ports の約束を型まで満たすかは、entrypoints/bootstrap.py の open_book で組み立てるところで確かめる。tests は、テストの書き方による指摘（None を返しうる値をそのまま使う、偽物の型など）が多く、直しても得るものが少ないので外している（2026-11-15 決定）。

## 4. 目指すフォルダ構成

```text
src/textbook_creator/
├── domain/
│   ├── layout.py        本のフォルダの中の置き場所（エージェントと取り決めたファイルの場所）
│   ├── design.py        設計書の形と、その機械の検査
│   ├── book.py          本・章とその状態、「人の判断待ち」
│   ├── genre.py         ジャンルの設定の型（GenreProfile）
│   ├── sources.py       参考文献と確認日、確かめ直す期限の判定
│   ├── feedback.py      読者のフィードバック
│   ├── ledger.py        決めごと台帳
│   ├── revisions.py     修正項目
│   ├── triage.py        候補の自動の振り分け
│   └── ports.py         保存・資料の取得・フィードバック・書き出し・通知の約束
├── workflow/            model/・runtime/・tracing/・ports.py
├── application/
│   ├── phases/          requirements/・plan/・write/・finish/・revise/
│   ├── update/          feedback.py・recheck.py・batch.py
│   └── books.py・loops.py・supervisor.py・ledger.py・revisions.py・chat/
├── adapters/            storage/・claude/・fake/・web_fetch/・feedback/・rendering/・notify/
├── genres/              tech_book.toml ほか（データ）
├── common/              files.py
└── entrypoints/         api/・cli.py・worker.py・batch.py・launchd.py・bootstrap.py
```

### 4.1 足すときに触る場所

| 足したいもの | 触る場所 |
| --- | --- |
| 新しいジャンル | `genres/<ジャンル>.toml` を 1 つ足す。コードは触らない |
| ジャンルで使い分ける新しい機能（例：章末の練習問題） | GenreProfile の features にスイッチを足し、application/phases/ と必要なら adapters/ に実装する |
| 外部のサービスへの接続 | domain か workflow に Protocol を足し、adapters/ に実装し、entrypoints/bootstrap.py で差し込む |
| 画面の API | entrypoints/api/routers/ にルーターを足し、処理は application/ のユースケースに書く |

## 5. 層をまたぐ約束

- **保存**：状態のファイルは「一時ファイルに書いてから置き換える」（common/files.py）。途中でプロセスが落ちても壊れたファイルを残さない。一時ファイルの名前は書くたびに変える（同じ名前だと、2 つのプロセスが同時に書いたときに中身が混ざる）。
- **同時に書き換える**：画面のサーバーとループは別のプロセスで、同じ本の状態のファイルを書き換える（サーバーの中でも、同時に来た要求は別のスレッドで動く）。台帳・修正項目・仕上げの状態を「読む → 変える → 書く」ときは、application/records.py の Ledger・Revisions・Finishing を通し、本ごとのロック（domain/ports.py の StateLock、実装は adapters/storage/lock.py の fcntl.flock。BookServices.lock）で囲む。実行のノードが進み具合（progress.json）を書くときも、同じロックで囲む。読んで判断してから書く手順（台帳の振り分け、機械の検査の取り込み）は、`locked()` で手順全体を囲む（ロックは入れ子にできる）。時間のかかる処理（ページの書き出しなど）はロックの外で行う。tests/application/test_concurrent_writes.py が 2 つのプロセスで確かめ、tests/application/test_records.py が「書く所はどれもロックの中」を見張る。
  - 囲んでいないもの：要件定義とチャットの会話（画面のサーバーだけが書く）。
  - fcntl を使うので、macOS と Linux だけで動く。
- **実行の記録**：runs/ は workflow が書き、画面は読むだけ（workflow/runtime/reader.py）。runs/ には関数の名前（`__qualname__`）だけを残し、モジュールのパスは残さない。なので、ファイルを移しても保存済みの実行は続きから動く。
- **進み具合を書き換えるのはコードだけ**：エージェントには書かせない（「終わった」と自己申告で書き換えられないようにする）。
- **テスト**：tests/ は src と同じ分け方にする。外部につながらずに動かせるよう、adapters は偽物に取り替える。

## 6. 決めた理由と参考にした資料

- **名前**：Cosmic Python（Architecture Patterns with Python）の domain・service_layer・adapters・entrypoints と、AWS Prescriptive Guidance のヘキサゴナルの構成に合わせた。service_layer は、一般的な呼び名の application にした。前の案の kernel は Python ではほとんど使われない名前なのでやめた。
- **ジャンルをプラグインにしない理由**：対象は章立ての入門書だけで、ジャンルの違いはプロンプトに渡す方針と機能のオンオフで表せる。成果物の形が違うもの（問題集など）を扱うと決めたときに、初めてプラグインを考える。
- **runs/ の保存を workflow に残す理由**：実行記録は workflow 自身の記憶で、標準ライブラリで書ける。外に出すと ports が増えるだけなので、DB に移すときに切り出す。

資料：

- [The Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)（Robert C. Martin）
- [Screaming Architecture](https://blog.cleancoder.com/uncle-bob/2011/09/30/Screaming-Architecture.html)（Robert C. Martin）
- [Architecture Patterns with Python, Appendix B](https://www.oreilly.com/library/view/architecture-patterns-with/9781492052197/app02.html)（Harry Percival・Bob Gregory）
- [Best practices for hexagonal architectures](https://docs.aws.amazon.com/prescriptive-guidance/latest/hexagonal-architectures/best-practices.html)（AWS Prescriptive Guidance）
- [Layers contract](https://import-linter.readthedocs.io/en/stable/contract_types/layers/)（import-linter）
- [ARCHITECTURE.md](https://matklad.github.io/2021/02/06/ARCHITECTURE.md.html)（matklad。この文書の書き方）
