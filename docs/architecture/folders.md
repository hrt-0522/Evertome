# 目指すフォルダ構成

この文書は、コードの構成の約束で、今を表す。構成を変えたら同じ PR で直す。書いてあることとコードが食い違っていたら、どちらかを直す。機能の設計は [design/](../design/overview.md)。

リポジトリの一番上は、サーバーとクライアントで分ける（[ADR 0093](../adr/0093-clients-folder.md)）。

```text
src/evertome/      サーバー（下の構成）
api/openapi.json   クライアントとサーバーの約束
contracts/         基盤どうしの約束の JSON Schema（Reading Room が写しを持つ）
clients/           クライアント。src/evertome を名指ししない（tests/test_client_layout.py）
├── web/           画面（React・Vite。ビルドは dist/、git に入れない）
├── app/           Tauri（デスクトップとモバイル。まだない。#154・#155）
└── python/        呼び出し側の部品と利用者向けの CLI（まだない。#152）
```

## 今の形

基盤を第一の分け方にする形（[ADR 0091](../adr/0091-platforms-first-layers-inside.md)）に移る途中。移り終えるまで、生成の `domain/`・`application/`・`adapters/` は直下にある。目指す形は下の「目指す形」。

```text
src/evertome/
├── domain/
│   ├── layout.py        本のフォルダの中の置き場所（エージェントと取り決めたファイルの場所）。場所を決めるだけで、フォルダも book.json も読まない（読むのは adapters/storage/book_files.py。約束は ports.py の BookFiles。#241。book.json の形は book.py の BookMeta、読み書きは adapters/storage/book_meta.py。#306。取り込んだ本かどうか（site_frozen）は、本を開くとき entrypoints/bootstrap.py の open_book が book.json から渡す。application は BookPaths を作り直さず services.paths を使う。#242）
│   ├── design.py        設計書の形と、その機械の検査
│   ├── book.py          本・章とその状態、「人の判断待ち」
│   ├── models.py        役ごとのモデルと、本ごとのモデルの組み合わせ（resolve_models。本番の本はいつも production、実験の本だけ書く役を替える。ADR 0096・#521）
│   ├── config_version.py 設定のバージョン（約束 1。結果を左右する設定の指紋 ConfigSnapshot。#512、ADR 0097）
│   ├── genre.py         ジャンルの設定の型（GenreProfile）
│   ├── sources.py       参考文献と確認日、確かめ直す期限の判定
│   ├── feedback.py      読者のフィードバック
│   ├── ledger.py        決めごと台帳
│   ├── link_visits.py   見に行ったリンクの記録（結果の見分け方、URL ごとのまとめ）
│   ├── revisions.py     修正項目
│   ├── triage.py        候補の自動の振り分け
│   ├── node_notes.py    ノードの結果のメモと章のメモの言い方（code と値。ADR 0083）
│   ├── changes.py       本文の差分：章の原稿を読むまとまりに分けて比べる（#239）
│   └── ports.py         保存・資料の取得・フィードバック・書き出し・通知の約束
├── workflow/            model/・runtime/・tracing/（記録を作る。名前は約束 2。文脈の属性は attributes.py）・ports.py
├── application/
│   ├── phases/          requirements/・plan/・write/・finish/・revise/
│   ├── update/          feedback.py・recheck.py・batch.py
│   └── books.py・loops.py・config_version.py（今のコードと本の設定から設定のバージョンを作り、books/.config-versions/ に残す。#512）・supervisor.py・ledger.py・revisions.py・link_visits.py・jobs.py（仕事を受け付けて列に積む JobBoard と、列から借りて動かす Worker。#149・#270）・events.py（変化のイベントの列と、本のフォルダの見回り。#150）・sessions.py（画面のクッキー。#151）・chapter_code.py（章のコードとみなすファイル。付録と検証で共通。#308）・artifacts.py（約束 4：本のバージョンの記録から章の並びと本文を読む。#341）・chapters.py（章の一覧と章 1 つ：進み具合・周の判定・修正項目をまとめて読む。#359）・traces.py（本 1 冊のトレース：仕事の単位を本の言葉にし、章の試行に周の判定を添える。#349）・status.py（本をまたいだ状態と「あなたの番」の決め方。どの入口も API の答えを読む。#379）・change_log.py（本の変更の記録：記録 1 件で本文が変わった章と差分。#239）・chat/
├── adapters/            storage/・claude/・fake/・web_fetch/・feedback/・rendering/・notify/・auth/（ID 提供元のアクセストークンを確かめる・外から開いた画面のログイン。#151・#283）・app_data.py（アプリのデータの置き場所）
├── genres/              tech_book.toml ほか（データ）
├── common/              files.py（壊れない書き込み・時刻）・text.py（文字の切り詰め）・timing.py（段ごとの秒数を測る。#312）・etags.py（資源の印と StaleError）・file_lock.py（fcntl のロック。本の状態と、Reading Room の望む状態を書き換える順番）
├── contracts/           基盤どうしの約束の型（標準ライブラリと Pydantic だけ）。telemetry.py＝約束 2「記録の名前と形」（属性の名前の一覧と spans.jsonl の 1 行。エンジンと観測が共有。#502）・evaluation.py＝約束 3「評価の記録」（#337）・artifacts.py＝約束 4「成果物を読む口」（#341）・delivery.py＝約束 5「公開できる本のバージョン」（#316）
├── delivery/            配布の基盤（docs/design/delivery.md、ADR 0047。生成を import しない・生成からも import されない。#317）
│   ├── domain/          publishing.py（公開の先・設定・URL）・deployments.py（配布の記録の規則。#319）・ports.py（SitePublisher・ReleaseStore・DeploymentLedger）
│   ├── application/     publishing.py（公開の設定・公開の先に置く）・deployments.py（置く・出す・上げる・戻す・記録を読む。#319）・telemetry.py（流れのスパンと 4 つの指標。#320）
│   └── adapters/        reading_room.py（テスト公開・公開・戻すの先を Reading Room にする：望む状態を書き換え、reading-room deploy で出し、出せたら push。#416、ADR 0066）・release_store.py（成果物の置き場と配布の記録のファイル）
├── evaluation/          評価の基盤（外からの採点。#506 で evaluations/ から改名。docs/design/evaluation.md、ADR 0038。生成・配布と互いに import しない。#339）
│   ├── domain/          rubric.py（物差し）・ports.py（章を読む口・採点役・結果を出す口）・machine.py（機械の採点役と最初の物差し。#343）・llm.py（LLM の採点役と、その物差し。#346）・runs.py（採点の 1 回と、その置き場の口。#346）・problem_sets.py（問題のセット：モデルを比べる決まった要件書と、その指紋。#523）
│   ├── application/     grading.py（章を物差しの項目ごとに採点して、約束 3 の記録にする）
│   ├── adapters/        telemetry.py（結果を OpenTelemetry の出来事として出す）・artifacts.py（採点する章を約束 4 で読む。#341）・run_store.py（採点の記録のファイル books/.evaluations/。#346）・duckdb_queries.py（採点の記録を DuckDB でその場で読み、点の推移にする。#506、ADR 0092）・problem_sets.py（同梱の問題のセットを読み、指紋の控えと照らす。#523）
│   └── problem_sets/    問題のセットの中身（<id>/v<番号>.json）と指紋の控え digests.json。使ったバージョンは書き換えない（ADR 0098）
├── observability/       観測の基盤（ADR 0091。生成・評価・配布・エンジンと互いに import しない。#503）
│   ├── domain/          aggregation.py（スパンの集計）・units.py（仕事の単位の切り方）・usage.py（日ごと・本ごとの費用と、問い合わせる期間。#534）・ports.py（記録を読む口）
│   ├── application/     runs.py（実行 1 つの合計・集計・仕事の単位・スパン・生ログ）・usage.py（本をまたいだ日ごとの費用。#534）
│   └── adapters/        duckdb_queries.py（全部の実行の spans.jsonl を DuckDB でその場で読む。本をまたいだ日ごとの費用 UsageQueries も（#534、ADR 0099）。決まった SQL・置き場の外は読ませない。#505、ADR 0092）・span_files.py（実行のフォルダの spans.jsonl・live.json・sessions/ を読む SpanFiles と、エンジンの口に差し込んで書く SpanFileWriter。#504）
└── entrypoints/         api/（routers/＝操作・jobs.py＝本ごとの仕事の列・schemas/＝送る中身と答えの型（資源ごとのファイル：books・runs・finish ほか。dialog.py は要件定義とチャットで共通、common.py は土台の ApiModel と型のパターンで使う空白の範囲 SPACES）・headers.py＝If-Match などのヘッダー・problems.py＝誤りの形・pagination.py＝一覧の区切り・version.py＝API のバージョン）・cli.py・worker.py（ワーカー：仕事の種類ごとの手順。#270）・batch.py・launchd.py・bootstrap.py・openapi_document.py（api/openapi.json を作る）・contract_schemas.py（基盤どうしの約束の JSON Schema を contracts/ に書き出す。Reading Room が写しを持つ。#415）・publishing.py（テスト公開・公開・戻すの流れ。生成と配布をつなぐ）・observing.py（観測の基盤の組み立て：エンジンの記録の置き場を SpanFileWriter にする configure_span_files（cli.main が最初に呼ぶ。#504）・runs/ ごとに RunTelemetry を使い回し、生成のトレースの読み替えに実行の一覧と仕事の単位を渡す。#503）・telemetry.py（OpenTelemetry の SDK と送り先の組み立て。#334）・web_build.py（配る画面を決める：手元のビルド clients/web/dist か、Release から受け取って static/ に入れたもの。git には入れない。#495・#496、ADR 0090・0093）・evaluating.py（公開に出ている本をあとから採点する流れ。配布・生成・評価をつなぐ。LLM の採点役を生成と同じ Claude の呼び方につなぐ ClaudeJudge。#343・#346）・experiments.py（問題のセットから組み合わせごとに実験の本を作り、要件書を確定してループを始める。組み合わせごとに比べる表も組む（進み具合・観測の合計・実験の採点。#524）。評価・観測・生成をつなぐ。#523）

infra/
└── auth0/               ID 提供元（Auth0）の設定（Terraform。docs/operations/identity-provider.md）
```

## 目指す形（ADR 0091。移り方は #502〜#507）

直下は基盤 4 つ・どの基盤にも属さない部品 3 つ・組み立て 1 つ。どの基盤の中も `domain/`・`application/`・`adapters/` の 3 層にそろえる。種類（evaluators・collectors・traces・metrics・logs など）のフォルダは作らない。

```text
src/evertome/
├── generation/       生成の基盤（今の domain/・application/・adapters/ を移す。#507）
│   ├── domain/       本・章・設計書・台帳・修正項目、生成が使う口（ports.py）
│   ├── application/  phases/・supervisor・chat/・site/ ほか。本の言葉でのトレースの読み替えもここ
│   └── adapters/     claude/・storage/・rendering/・versioning/・auth/ ほか
├── evaluation/       評価の基盤（#506 で evaluations/ から改名済み）
│   ├── domain/       物差し・採点役・採点の 1 回
│   ├── application/  採点・点の推移・設定 A と B の比較
│   └── adapters/     約束 4 で章を読む・結果を OpenTelemetry に出す・採点の記録のファイル・DuckDB で読む
├── observability/    観測の基盤（#503 で立てる）
│   ├── domain/       仕事の単位の切り方・集計の決まり
│   ├── application/  問いごとの手順：実行の合計・本をまたいだトレース・費用・待ち・失敗率
│   └── adapters/     記録のファイルの書き手（Collector までのつなぎ。#504）・DuckDB で読む（#505）
├── delivery/         配布の基盤（今のまま）
├── workflow/         エンジン：model/・runtime/・tracing/（記録を作るだけ。置く・読む・集計するは観測）
├── contracts/        基盤どうしの約束 1〜5 の型。telemetry.py＝約束 2「記録の名前と形」（#502）
├── common/           ファイル・時刻・ロック
├── manual/           同梱の使い方
└── entrypoints/      組み立てと窓口：api/・cli.py・worker.py・bootstrap.py・mcp/（#153）。2 つ以上の基盤をつなぐのはここだけ
```

基盤どうしは互いを import しない（import-linter の independence の契約）。物理で分けるときは、その基盤に自分の `entrypoints/` を足す（ADR 0091 の「物理で分けるときの道筋」）。

## 足すときに触る場所

| 足したいもの | 触る場所 |
| --- | --- |
| 新しいジャンル | `genres/<ジャンル>.toml` を 1 つ足す。コードは触らない |
| ジャンルで使い分ける新しい機能（例：章末の練習問題） | GenreProfile の features にスイッチを足し、application/phases/ と必要なら adapters/ に実装する |
| 外部のサービスへの接続 | domain か workflow に Protocol を足し、adapters/ に実装し、entrypoints/bootstrap.py で差し込む |
| 画面の API | entrypoints/api/routers/ にルーターを足し、処理は application/ のユースケースに書く。入出力は Pydantic の型にし、`evertome openapi` で api/openapi.json を作り直す（決まりは design/api.md） |
