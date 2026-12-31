# フォルダ構成

この文書は、コードの構成の約束で、今を表す。構成を変えたら同じ PR で直す。書いてあることとコードが食い違っていたら、どちらかを直す。機能の設計は [design/](../design/overview.md)。

リポジトリの一番上は、サーバーとクライアントで分ける（[ADR 0093](../adr/0093-clients-folder.md)）。

```text
src/evertome/      サーバー（下の構成）
api/openapi.json   クライアントとサーバーの約束
contracts/         基盤どうしの約束の JSON Schema（Reading Room が写しを持つ）
clients/           クライアント。src/evertome を名指ししない（tests/test_client_layout.py）
├── web/           画面（React・Vite。ビルドは dist/、git に入れない）
├── app/           Tauri（デスクトップとモバイル。旧案、当面見送り。#154・#155）
└── python/        呼び出し側の部品と利用者向けの CLI（旧案、当面見送り。#152）
```

上の `app/` と `python/` は旧案の置き場で、現在の `clients/` にあるのは `web/` だけ（[ADR 0108](../adr/0108-web-and-mcp.md)）。

## 今の形

基盤を第一の分け方にする形（[ADR 0091](../adr/0091-platforms-first-layers-inside.md)）。直下は基盤 4 つ（generation・evaluation・observability・delivery）・どの基盤にも属さない部品 3 つ（workflow・contracts・common）・同梱の使い方（manual）・組み立て 1 つ（entrypoints）。どの基盤の中も `domain/`・`application/`・`adapters/` の 3 層にそろえる。種類（evaluators・collectors・traces・metrics・logs など）のフォルダは作らない。移り方は #502〜#507 で済んだ。

```text
src/evertome/
├── generation/          生成の基盤（要件書から本を作り、直し続ける。#507 で直下の domain/・application/・adapters/ を移した）
│   ├── domain/
│   │   ├── layout.py        本のフォルダの中の置き場所（エージェントと取り決めたファイルの場所）。場所を決めるだけで、フォルダも book.json も読まない（読むのは generation/adapters/storage/book_files.py。約束は ports.py の BookFiles。#241。book.json の形は book.py の BookMeta、読み書きは generation/adapters/storage/book_meta.py。#306。取り込んだ本かどうか（site_frozen）は、本を開くとき entrypoints/bootstrap.py の open_book が book.json から渡す。application は BookPaths を作り直さず services.paths を使う。#242）
│   │   ├── design.py        設計書の形と、その機械の検査
│   │   ├── book.py          本・章とその状態、「人の判断待ち」
│   │   ├── models.py        役ごとのモデルと、本ごとのモデルの組み合わせ（resolve_models。本番の本はいつも production、実験の本だけ書く役を替える。ADR 0096・#521）
│   │   ├── config_version.py 設定のバージョン（約束 1。結果を左右する設定の指紋 ConfigSnapshot。#512、ADR 0097）
│   │   ├── ledger.py        決めごと台帳
│   │   ├── link_visits.py   見に行ったリンクの記録（結果の見分け方、URL ごとのまとめ）
│   │   ├── revisions.py     修正項目
│   │   ├── triage.py        候補の自動の振り分け
│   │   ├── node_notes.py    ノードの結果のメモと章のメモの言い方（code と値。ADR 0083）
│   │   ├── changes.py       本文の差分：章の原稿を読むまとまりに分けて比べる（#239）
│   │   └── ports.py         保存・資料の取得・フィードバック・書き出し・通知の約束
│   ├── application/
│   │   ├── phases/          requirements/・plan/・write/・finish/・revise/
│   │   └── books.py・loops.py・config_version.py（今のコードと本の設定から設定のバージョンを作り、books/.config-versions/ に残す。#512）・supervisor.py・ledger.py・revisions.py・link_visits.py・jobs.py（仕事を受け付けて列に積む JobBoard と、列から借りて動かす Worker。#149・#270）・events.py（変化のイベントの列と、本のフォルダの見回り。#150）・sessions.py（画面のクッキー。#151）・chapter_code.py（章のコードとみなすファイル。付録と検証で共通。#308）・artifacts.py（約束 4：本のバージョンの記録から章の並びと本文を読む。#341）・chapters.py（章の一覧と章 1 つ：進み具合・周の判定・修正項目をまとめて読む。#359）・traces.py（本 1 冊のトレース：仕事の単位を本の言葉にし、章の試行に周の判定を添える。#349）・status.py（本をまたいだ状態と「あなたの番」の決め方。どの入口も API の答えを読む。#379）・change_log.py（本の変更の記録：記録 1 件で本文が変わった章と差分。#239）・chat/
│   └── adapters/        storage/・claude/・codex/（公式 SDK の排他実行）・fake/・rendering/・notify/・versioning/・documents/・process/・auth/（ID 提供元のアクセストークンを確かめる・外から開いた画面のログイン。#151・#283）・app_data.py（アプリのデータの置き場所）
├── workflow/            model/・runtime/・tracing/（記録を作る。名前は約束 2。文脈の属性は attributes.py）・ports.py
├── common/              files.py（壊れない書き込み・時刻）・text.py（文字の切り詰め）・timing.py（段ごとの秒数を測る。#312）・etags.py（資源の印と StaleError）・file_lock.py（fcntl のロック。本の状態と、Reading Room の望む状態を書き換える順番）
├── contracts/           基盤どうしの約束の型（標準ライブラリと Pydantic だけ）。telemetry.py＝約束 2「記録の名前と形」（属性の名前の一覧と spans.jsonl の 1 行。エンジンと観測が共有。#502）・evaluation.py＝約束 3「評価の記録」（#337）・artifacts.py＝約束 4「成果物を読む口」（#341）・delivery.py＝約束 5「公開できる本のバージョン」（#316）
├── delivery/            配布の基盤（docs/design/delivery.md、ADR 0047。生成を import しない・生成からも import されない。#317）
│   ├── domain/          publishing.py（公開の先・設定・URL）・deployments.py（配布の記録の規則。#319）・ports.py（SitePublisher・ReleaseStore・DeploymentLedger）
│   ├── application/     publishing.py（公開の設定・公開の先に置く）・deployments.py（置く・出す・上げる・戻す・記録を読む。#319）・telemetry.py（流れのスパンと 4 つの指標。#320）
│   └── adapters/        reading_room.py（テスト公開・公開・戻すの先を Reading Room にする：GitHub の API で Release に置き、望む状態を書き換え、テスト公開なら preview を進める。#417、ADR 0106）・release_store.py（成果物の置き場と配布の記録のファイル）
├── evaluation/          評価の基盤（外からの採点。#506 で evaluations/ から改名。docs/design/evaluation.md、ADR 0038。生成・配布と互いに import しない。#339）
│   ├── domain/          rubric.py（物差し）・ports.py（章を読む口・採点役・結果を出す口）・machine.py（機械の採点役と最初の物差し。#343）・llm.py（LLM の採点役と、その物差し。#346）・runs.py（採点の 1 回と、その置き場の口。#346）・problem_sets.py（問題のセット：モデルを比べる決まった要件書と、その指紋。#523）
│   ├── application/     grading.py（章を物差しの項目ごとに採点して、約束 3 の記録にする）
│   ├── adapters/        telemetry.py（結果を OpenTelemetry の出来事として出す）・artifacts.py（採点する章を約束 4 で読む。#341）・run_store.py（採点の記録のファイル books/.evaluations/。#346）・duckdb_queries.py（採点の記録を DuckDB でその場で読み、点の推移にする。#506、ADR 0092）・problem_sets.py（同梱の問題のセットを読み、指紋の控えと照らす。#523）
│   └── problem_sets/    問題のセットの中身（<id>/v<番号>.json）と指紋の控え digests.json。git-basics と、見せ方を何も書かない server-queues。使ったバージョンは書き換えない（ADR 0098）
├── observability/       観測の基盤（ADR 0091。生成・評価・配布・エンジンと互いに import しない。#503）
│   ├── domain/          aggregation.py（スパンの集計）・units.py（仕事の単位の切り方）・usage.py（日ごと・本ごとの費用と、問い合わせる期間。#534）・ports.py（記録を読む口）
│   ├── application/     runs.py（実行 1 つの合計・集計・仕事の単位・スパン・生ログ）・usage.py（本をまたいだ日ごとの費用。#534）
│   └── adapters/        duckdb_queries.py（全部の実行の spans.jsonl を DuckDB でその場で読む。本をまたいだ日ごとの費用 UsageQueries も（#534、ADR 0099）。決まった SQL・置き場の外は読ませない。#505、ADR 0092）・span_files.py（実行のフォルダの spans.jsonl・live.json・sessions/ を読む SpanFiles と、エンジンの口に差し込んで書く SpanFileWriter。#504）
└── entrypoints/         api/（routers/＝操作・jobs.py＝本ごとの仕事の列・schemas/＝送る中身と答えの型（資源ごとのファイル：books・runs・finish ほか。dialog.py は要件定義とチャットで共通、common.py は土台の ApiModel と型のパターンで使う空白の範囲 SPACES）・headers.py＝If-Match などのヘッダー・book_pages.py＝本のページに付ける CSP と掲載コードの実行環境の配信・problems.py＝誤りの形・pagination.py＝一覧の区切り・version.py＝API のバージョン）・cli.py・worker.py（ワーカー：仕事の種類ごとの手順。#270）・launchd.py・bootstrap.py・openapi_document.py（api/openapi.json を作る）・contract_schemas.py（基盤どうしの約束の JSON Schema を contracts/ に書き出す。Reading Room が写しを持つ。#415）・publishing.py（テスト公開・公開・戻すの流れ。生成と配布をつなぐ）・observing.py（観測の基盤の組み立て：エンジンの記録の置き場を SpanFileWriter にする configure_span_files（cli.main が最初に呼ぶ。#504）・runs/ ごとに RunTelemetry を使い回し、生成のトレースの読み替えに実行の一覧と仕事の単位を渡す。#503）・telemetry.py（OpenTelemetry の SDK と送り先の組み立て。#334）・web_build.py（配る画面を決める：手元のビルド clients/web/dist か、Release から受け取って static/ に入れたもの。git には入れない。#495・#496、ADR 0090・0093）・evaluating.py（公開に出ている本をあとから採点する流れ。配布・生成・評価をつなぐ。LLM の採点役を生成と同じ Claude の呼び方につなぐ ClaudeJudge。#343・#346）・experiments.py（問題のセットから組み合わせごとに実験の本を作り、要件書を確定してループを始める。組み合わせごとに比べる表も組む（進み具合・観測の合計・実験の採点。#524）。評価・観測・生成をつなぐ。#523）

infra/
└── auth0/               ID 提供元（Auth0）の設定（Terraform。docs/operations/identity-provider.md）
```

基盤どうしは互いを import しない（import-linter の independence の契約）。物理で分けるときは、その基盤に自分の `entrypoints/` を足す（ADR 0091 の「物理で分けるときの道筋」）。

## 章の静的教材

### 説明ごとの学習目標で教材を選ぶ

generation/domain/design.py の節の points に説明、目標、教材の順、理由、静的な代替をまとめる。既刊の文字列も受け付ける。計画・執筆・検査は共通の MaterialFinding で表現の不足と不具合・設定ミスを分ける。（[ADR 0110](../adr/0110-material-selection.md)）

種類を選ぶ前に、読者が頭の中で追う変化と動かし方（motion）を決める。domain/motion_checks.py が抜けと食い違いを調べ、計画レビューは動く教材のない説明を「動かさずに分かるか」で 1 件ずつ判定する。分からない説明は担当の部に戻す。（[ADR 0118](../adr/0118-motion-judgement.md)）

### 教材を章の組み立て時に静的ファイルへ展開する

generation/application/site/lessons.py が節と項目の印を展開する。flow-v1 は平文の手順だけを受け取り SVG を直接作る。章の検査とバージョンからの再構築は同じ処理を通り、既刊の HTML 図は従来の PNG にする。（[ADR 0111](../adr/0111-static-templates.md)）

### 読者の整数計算を専用 Worker で解釈する

site/editor.js は操作ごとに静的な python-int.js を Worker として起動し、停止・初期化・終了・1秒経過で破棄する。入力は Python の整数代入・単一演算・print と限定した反復だけを解釈する。出力は1024文字まで。（[ADR 0112](../adr/0112-python-integer-worker.md)）

### 勾配降下のアニメーション

generation/domain/design.py の Gradient は損失 x² の更新列を計算して最終値と照合する。
site/lessons.py は数表と SVG を同じ列から作り、gradient.js はキー操作やタイマーで表示する行を選ぶ。
読者が学習率を変えると再生を止め、初期値から x を毎回 (1 − 2 × 学習率) 倍して
全ステップを求め直す。図の横軸は今回の |x| の最大値、縦軸はその二乗で正規化する。
学習率が 1 未満なら原点に近づき、1 より大きいと原点以外からは発散する。
初期化では生成時の値と座標を復元する。動画とコードの初期例は変えない。
動きを抑える設定では連続再生を止める。JavaScript が無効でも数表を開ける。

### 動く図（stage）

generation/domain/stage/ が、設計にある制限した Python の手順を動かしてコマにする。spec.py は設計の形、
program.py は構文の制限と回数の上限、scene.py は並び・木・つながり・表・グラフの配置、frames.py は
つまみの全部の組み合わせの実行、checks.py は問いの正答や印の意味との照合と、意味のないつまみの検出を持つ。題材の名前は持たない。
site/stages.py がコマのデータと全コマの文章を章に入れ、stage.js は描くだけ。条件に合わせるボタンは、押すと答えが選ばれ、その値が問題文にないときだけ出さない。
adapters/rendering/stages.py は幅 320 と 900 の Chromium で全コマを動かし、計算したコマと照らす。
計画の機械の検査でも、site/stage_trial.py が動く図だけを仮のページに並べて同じ検査をし、文字の重なりとはみ出しを
書く前に担当の部へ返す（#673）。ブラウザを起動できないときは計画を止めず、章の検査に任せる。
途中のコマの画像は write/stages/ に置き、内容の検査役が見る（本の記録には入れない）。
計画・執筆・検査の役への指示は application/stage_guide.py。（[ADR 0117](../adr/0117-stage.md)）
設計の検査（checks.py）は、隅の点にしか見えない線と、最初の表示や、最初の設定のまま進めた先に出る問いの答えも返す（[ADR 0124](../adr/0124-stage-legibility.md)）。
コマの説明に ['a', 'b'] のようなコードの書き方が出ていれば、それも返す（#675）。

### 掲載コードで使える Python

site/lab_policy.py が、生成時と読者の Worker の両方で同じ検査をする。クラス・集合・例外・collections・heapq・bisect・random まで使える。属性は一覧と、例の中で自分で定義した名前だけ。モジュールの属性は一覧だけで、標準のモジュールは決めた名前だけを写して渡す。中身を変えたら site/listings.py の PIN と、Reading Room の runtime.py の指紋を一緒に直す。（[ADR 0116](../adr/0116-listing-runtime.md)・[ADR 0119](../adr/0119-lab-structures.md)）

### 動画と字幕

generation/adapters/rendering/video.py は動画がある本の生成時だけ ffmpeg（libvpx-vp9）と
ffprobe を使う。320×240 の更新列と同じ値から application/site/lessons.py が WebVTT と
書き起こしを作る。既存素材は assets/ 内の WebM（VP8/VP9、最大1920×1080、8 MiB）と
書き起こしを指定する。ファイル名は小文字の英数字、ハイフン、下線で、拡張子は .webm。
配布先では同じオリジンの video/webm と text/vtt を標準の video 要素で読む。

### テンプレートの改善

entrypoints/template_feedback.py が指定された本の最新版を読み、generation/application/feedback.py
が不足を種類と機能名でまとめる。検査対象は一時的な写しで再構築する。
[実行手順](../development/template-feedback.md) を参照。

## 足すときに触る場所

| 足したいもの | 触る場所 |
| --- | --- |
| 新しいジャンル | まだ形がない（ジャンルの設定は [migration.md](migration.md) の 5） |
| ジャンルで使い分ける新しい機能（例：章末の練習問題） | GenreProfile の features にスイッチを足し、generation/application/phases/ と必要なら generation/adapters/ に実装する |
| 外部のサービスへの接続 | generation/domain か workflow に Protocol を足し、generation/adapters/ に実装し、entrypoints/bootstrap.py で差し込む |
| 画面の API | entrypoints/api/routers/ にルーターを足し、処理は基盤の application/ のユースケースに書く。入出力は Pydantic の型にし、`evertome openapi` で api/openapi.json を作り直す（決まりは design/api.md） |

実験本の Codex 応答は実行時依存の jsonschema で検証し、失敗理由は日英の辞書で表示する。

実験本では bootstrap の RoutedExecutor が役ごとに振り分ける。codex/executor.py は
内容検査・修正内容検査・章執筆を読み取り専用で実行し、執筆のみアプリが対象章の
draft.html と references.tsv を保存する。複数ページを直す fixer は Claude のまま。

entrypoints/model_catalog.py は実験作成用に提供元の一覧と対応する役をまとめる。Claude は anthropic、Codex は openai-codex を使う。生成側の Claude は claude-agent-sdk を使う。

### 説明ごとの教材の連携

[実験ノート](../development/linked-learning-workspace.md)は既存の教材を組み合わせる。
`Explanation.link` が `rate-percent` のときだけ `site/lessons.py` が一つの領域にまとめる。
`editor.js` は [Worker の制限](../adr/0112-python-integer-worker.md)を保ち、
現在の実行から返った整数だけを同じ領域の `gradient.js` に渡す。古い応答は無視する。
読者が入力したコードや結果を保存・送信しない。初期例の損失列と動画は生成時のまま残す。

### 説明に合わせて予想と検証を組み立てる

新しい計画では、要件の読者と目標から各節の points に Explanation を作る。
practice に誤解、配置先の語句、操作、観察する量、条件を変えた二つの試行を記録する。
章頭の到達目標を章末の初見問題で使えるかは計画・執筆・改稿の検査役が照合する。

たとえば毎分5人を受け付ける窓口で、毎分6人が来るときの1分後と、毎分8人のときの
3分後を予想する。比較する量が列の長さなら、compare で条件を切り替え、予想した後で
人数とその理由を開く。手順を示す図も必要なら同じ項目の kinds に svg を指定する。
本文には対応する段落直後か設問の末尾に `<!--material:1.1:1:compare-->` を置く。
番号は節と節内の項目の順を表す。図と問いが同じ印から展開される。

- domain/design.py は対応する操作、選択肢、重複、操作値の範囲と刻み、明示した座標や代入を検査する。
  自由文の因果や正答は検査役が確認する。計画の再試行上限でも未対応なら不足を記録し、
  有効な試行は紙上で答えを開く paper にする。重複などで試行も使えないときは代替説明を使う。
- site/lessons.py は設計と原稿の節・項目・種類、直前の説明の語句と印の個数を照合する。
  執筆の関門は問題と解消した指摘を各回の practice.json に記録する。改稿候補も同じ規則で探す。
- 既刊の文字列の項目、種類のない従来の印、平文の代替説明を持つ旧式の data-inline も読める。
  操作図を含む章だけに固定の inline.css と inline.js を添える。原稿からコードを実行しない。
  専用図の対象の式と入力順は application/prompts.py の INLINE_GUIDE にまとめた。
  位置更新の入力は x、eta、grad、数値、括弧と四則演算に制限する。
  初回・入力・段階の変更時に表示を更新し、画像の寸法を保って後続の画像を遅延読み込みにする。
  動画は再生まで先読みしない。

### 掲載コードを直下で実行する

[ADR 0116](../adr/0116-listing-runtime.md) の掲載例は domain/design.py の Listing に
ファイル名、期待する標準出力、順序付きの PNG 名、固定応答、静的な代替の理由を持つ。
site/listings.py は章内のコードと code/章ID/ のファイルを照合する。
HTML のエスケープと末尾の改行一つだけを吸収する。表示だけの例は
verify/章ID/ファイル名.json に記録した sha256 と stdout を照合する。
原稿の Python は lab_policy.py で構文を検査する。lab-worker.js にこの規則を組み込んだ
バイト列を生成し、配布先と同じ SHA-256 を確認する。lab.js と lab.css が操作を担当する。

実行検査は Renderer.verify_programs を通す。adapters/rendering/lab.py が別プロセスの
Chromium で例ごとに Worker を作り、標準出力と PNG の名前、順、復号、単色の図を検査する。
同じ描画処理の中では、Worker・入力・期待結果が同じ成功済みの例を再利用する。
要件書にある Python のバージョンでの実行は Renderer.run_versions を通す。
application/site/listing_versions.py がバージョンを読み、記録を検査役に渡す。
adapters/rendering/python_versions.py が計算機の Python を探し、
lesson_host.py をその Python の別プロセスで動かす（ADR 0131）。
同じ実行環境は、画面のサーバーも /lab-v1/ で配る（adapters/rendering/lab_runtime.py と
entrypoints/api/book_pages.py。[ADR 0123](../adr/0123-book-pages-in-screen.md)）。
adapters/rendering/lab-runtime.json には取得元、取得時とブラウザで使うときの指紋を格納する。
通常は ~/.cache/evertome/lab-v1 に初回取得する。オフラインでは読み込みだけを行う。
配布用に組み立てた lab-v1 ディレクトリを環境変数 EVERTOME_LAB_RUNTIME に指定すると、
そのファイルだけを照合して使う。実行検査と差し戻しの回帰テストは次のように実行できる。

```sh
EVERTOME_LAB_RUNTIME=/path/to/lab-v1 uv run pytest -q \
  tests/generation/application/site/test_listings.py \
  tests/generation/application/test_practice_graph.py
```

### 要件から操作教材を検証する

新規計画では章の interactions に要件の原文、必要な操作、観測量を指定する。
計画役が各説明の practice へ具体化し、操作が理解に寄与しない場合は reading_only に理由を書く。
実現できない約束は unmet に残す。機械検査の不合格と内容査読は別々に最大4回。毎回機械検査を先に通すため、通し番号は最大7周になる。直近の査読の指摘を担当に返し、修正後に機械検査で上限に達した場合も、未確認の査読指摘を未解決として残す。
紙上の代替があっても、明示された自由な数値変更を固定比較で済ませた場合は未達になる。
自然文の解釈は計画・査読役が担い、機械検査は宣言の対応関係と、明示的な数列操作の表現を補助的に確認する。

- generation/application/validation.py が構造化出力の失敗からスキーマ上の項目名、添字と定型の修正方法を取り出す。直近の失敗を同じ実行の同じノードに渡し、受理後に消す。例外の入力や任意の辞書キーは転記しない。計画役には、落ちた出力そのものも runs/<実行>/rejected/ から返し、指摘の所だけ直させる（[ADR 0120](../adr/0120-repair-rejected-plan.md)）。
- 計画は、構成と部を保存するたびに残りの部を design/unfinished.json に書く。確定前に失敗で終わった計画を同じ要件で始め直すと、残りの部から続ける。確定すると消す（[ADR 0121](../adr/0121-continue-failed-plan.md)）。
- generation/domain/line_contract.py は数直線の指標・形・色と表示の決まりを計画、執筆、改稿、査読と実描画検査で共有する。規約の矛盾は構成へ、設問の矛盾は詳細へ、本文だけの誤りは執筆へ戻す。表示自体の不一致は組立の保留にする。
- 再計画が不成立で終わっても、ほかに計画へ戻せる章があれば、次の計画を始める（application/app.py の `following`）。結果を残さずに取り消された計画は繰り返さない。
- application/review_returns.py は執筆前の設計保留を欠損修復から除き、改稿で初めて見つかった設計指摘も復元後の章に結び付ける。再計画後は章全体を再検査し、単章の元依頼は内容と出典の両方が根拠付きで確認した場合だけ閉じる。計画の機械検査の上限で残った旧査読は、対象版の変更有無と未確認を記録する。
- 前の【組立】の指摘は、検査役がいまのページで確かめて外すか残すかを決める。一度外した指摘は、次の周で聞き直さない。道具のコードが変わったら、止めたときのままの章を 1 回だけ検査し直す。`limitations` は記録で、合格に必要な未確認は `errors` に入る（[ADR 0125](../adr/0125-false-holds.md)）。
- 再計画（phases/plan/repair.py）は、受け持った章と、指摘が名指しした本全体の決まりの行だけを変える。どの行か分からない決まりへの指摘は改善に残す（[ADR 0128](../adr/0128-replan-conventions.md)）。
- generation/domain/series.py は初期値2〜16個、範囲、刻み、単位と観測量を受け取る。各試行は初期列からの1件の追加か変更。平均、中央値、和、最小、最大、範囲幅、個数、末尾と先頭の差から選ぶ。宣言に式やスクリプトは含めない。
- generation/application/site/series.js と series.css は該当する章だけが読み込む。点の移動、値の追加・削除、計算の理由、予想と別条件、初期化を同じ図で試せる。JS 無効時は静的な説明と折り畳んだ解答を残す。
- generation/adapters/rendering/learning.py は組み立てた章と固定の JS・CSS だけを Chromium に渡す。外部通信を遮断し、幅320pxで操作し、数列の表示値と座標を Python の計算に照らす。generation/application/site/quality.py が査読と再検査を結び付ける。未実測、再計算の不一致、査読不足は執筆・改稿へ戻す。新しい操作教材の再構築では原稿・設計、査読記録、操作結果の一致も要求する。

#### 数直線と比較する値（#641）

- 構成の interactions と各節の説明、原稿、描画後の節で数直線の約束を照合する。操作には series、紙上には practice.number_line を使う。後者には label、unit、data、low、high、step、metrics を指定する。点だけを示すときは metrics を空にする。手順図だけでは数直線の代わりにならない。
- generation/application/site/number_lines.py が静的な図を作り、series.js は同じ図の点と凡例を更新する。平均・中央値・最小値・最大値は同じ目盛りの別段に異なる形で示す。個数・合計・範囲幅・差は数値欄で扱う。予想前には答えを伏せ、JS がない場合も初期値の印と各解答は個別に開ける。
- action と observe は設計・査読用に残し、読者には条件・操作量・予想の問いを出す。明示された文体や制作指示の混入は計画時に調べる。Chromium は幅 320px で初期表示と変更後を調べ、数値欄と別に印の形・実座標・可視性、凡例の値と単位を確かめる。自由な言い換えや説明の意味は査読でも確認する。

#### 設問の表示と差し戻し（#637）

- 著者が書く本文は前提と印まで。問い・選択肢・結果・理由は practice.trials の一組から作る。手順図の description は図注と代替テキストに使う読者向けの説明。旧設計で作図指示と判定したときは labels の手順を順に読めるようにする。
- JS 無効時と紙上問題では、初期値、変更条件、問い、選択肢を先に表示し、各問の答えと理由、補足は別々に開く。fallback は掲載可能な補足だけに使い、併設教材に再掲しない。組み立て側は数列の整数に不要な小数部を付けない。
- Chromium で閉じた教材全体を照合し、キーボードで開閉して内容を検査する。paper は JS 有効・無効の両方で確認する。quality_version 2 の実測には紙上問題の開閉も残す。旧版の再構築でも開閉を検査し、従来の操作実測と指紋を比べる際は旧版にない紙上問題を除く。シミュレーションの紙上問題には実測の証跡を作らない。
- errors は誤答、先出し、内部指示の露出、重複、明示要件違反などに限る。好みは improvements に記録する。意味の同じ別表現や図のわかりやすさは査読でも確認する。指摘は一件ずつ、問題、場所、根拠、修正案を返す。

#### 実行査読からの再計画（#642）

- `application/review_returns.py` が内容と出典の両査読を読み、章の進捗の `review_return` に担当と検査時の状態を残す。通常は執筆、【設計】は対象部の細分化、【設計】【全体】は構成に戻す。【組立】は本体での対処が必要であり、混在する別の指摘を直しても保留を解かない。
- `phases/plan/repair.py` は確定済みの版から指定された章の構成項目・詳細だけを更新した案を作る。部と章の順・題・他章は固定する。案は実行のチェックポイントに保存し、承認までは作業場も確定版も更新しない。採用時に要件・親版・原稿等を再照合する。未変更、範囲外の修正が必要な場合や査読上限では前版を保ち、章に理由を記録する。実行からの自動差し戻しは章あたり最大 2 回。通常の検査の周・試行の上限も維持する。
- `app.py` の次工程判定を見回りと `verify_learning` が共有する。停止や要件の変更を優先し、仕上げ後の自動改稿は `auto_revise` に従う。保留章の部分修正は仕上げで直接当てず、修正項目として記録する。組立・設計の未解決や検査後に変更された原稿は自動改稿しない。
- 検証では `runs/<実行>/quality-plan-<周>.json` の採用版と親版、構成と各部の内容、担当の実行周を確定ファイルと査読の記録に照合する。変更していない範囲だけ親版をたどり、最初の全体計画まで確かめる。証跡のない旧版は新しい実証には使わない。
- 再計画で変更できるのは対象の章だけなので、対象外の章だけへの指摘では止めない。機械の検査は quality-plan の outside、査読は改善の提案に残す（#671）。

#### 図・演習・解答の順序（#639）

- 構成の interactions に図の位置 figure_position、構造 layout、解答順 answer_order、数列の入力単位 unit を必要に応じて記録する。計画の機械検査は一つの説明で同時に満たすかを調べ、執筆前に担当へ戻す。明示要件を満たせず上限に達したら未解決に残す。
- 操作の stage は章の動く図、code は fallback のない掲載コードで果たす。実現できないと記録された未達は一度だけ見直させ、残ればレビューに進む。未解決が止めるのは受け持つ章の執筆だけ（[ADR 0122](../adr/0122-scoped-unmet.md)）。
- 新規計画では位置の指定を省いた場合も、要件の抜粋と個々の説明から、図の手順を紙に写しながら解く指示や図の直後の出題を照合する。直列の図で「なら」が続く場合は隣り合う条件の判断対象と値を比べ、単なる仮定や明示的な順次手順を区別する。この検査で既存設計の再構築時に配置を変えたり、再計画を求めたりしない。
- 本文には前提の段落の直後に印を一つだけ置く。svg.position が before なら図が演習に先行する。省略時は従来どおり演習の後で kinds 順に展開する。labels は直列の共通手順で、branches があれば最後から各条件に分かれる。複数段の分岐や合流は表せない。
- practice.answer_order は既定の result-first で結果、理由の順。reason-first は why に途中式を置いてから結果を示す。数列の ascending-first では初期列に各試行の操作を独立に反映し、昇順の全項、結果、理由の順で示す。数値文字列は単位なしで検算し、表示時に対象の単位を付ける。個数には「個」を使う。
- Chromium は初回の組み立てと再構築で、図の前後関係・共通手順・分岐と図注、解答の開閉、途中式と単位を照合する。操作版では選んだ値と実測を比べ、誤った原因を一律に断定しない。本文と補足の意味の差や分岐条件の妥当性は査読でも調べる。必須の説明の欠落と、補足を短くするだけの提案を区別する。

#### 公式 SDK に接続した環境での検証

アプリから試す場合は新規の独立した本で「作り物で動かす」をオフにし、読者、前提、到達目標、範囲、分量と必要な読者操作を要件書で確定する。計画、執筆、仕上げ、修正を通常の順で実行する。設計、原稿、ページを手で補わない。停止中の検証本を実行記録込みで指定すると、一時コピーで検査と静的サイト再構築を行う。実行記録は本の Git 履歴には含まれない。

```sh
uv run python -m evertome.entrypoints.verify_learning --audit /path/to/book > report.json
```

別途、同じ生成グラフを一括で試すときだけ、アプリが管理する本の外に存在しない作業先を指定する。公式 SDK の利用枠を消費する。生成ループは最大6回のグラフ起動、2時間のタイムアウト付き。ログイン未設定時は生成を始めない。新しい実験本に入る初期入力は要件書だけ。既定の題材は四則演算を知る人が外れ値のあるデータで代表値を選ぶ短い1章。別題材は要件書の JSON を指定する。やり直すときは別の空の作業先を使う。

```sh
uv run python -m evertome.entrypoints.verify_learning --new /path/to/fresh-run > report.json
uv run python -m evertome.entrypoints.verify_learning --new /path/to/another-run --requirements requirements.json > another.json
```

- 終了値0は検証合格。終了値1の場合は JSON の problems と章別の attempts を確認する。起動失敗やタイムアウト時は報告を作れない場合がある。実行途中の本は停止後に --audit で調べる。
- runs/実行ID/spans.jsonl に役、応答モデル、入力と構造化応答の SHA-256、呼び出し元と試行を記録する。代役の substitute や由来不明の記録では実モデルの検証は通らない。指紋は照合用で、改ざん防止の署名ではない。
- runs/実行ID/quality-plan-周.json に計画検査、write/measurements/ に直近の操作実測、write/rounds/ と revise/rounds/ の各周の quality.json に検査結果、write/accepted/ に判定と査読の対応を残す。報告は検証本と同様に非公開で扱う。
- 執筆・改稿中の章チェックは実測を試すだけで保存も削除もしない。正式検査が実測を更新する。数列は刻みを千分の一単位で計算し、表示、正答、独立検算を小数第7位で四捨五入して照合する。掲載コードの標準出力は表示結果を文字列で照合する。
- 検証本の監査では計画と査読の実行を照合し、採用した章または部分改稿の実行・試行・周・役と査読内容の指紋を確認する。仕上げは部と全体に加え、図がある組だけ図査読も確認する。旧設計の組み立てに新しい証跡は要求しない。証跡のない過去の実行は新しい実証の合格には使えない。
- 検証コマンドは配布や公開設定の変更を行わない。実行例を含む本ではオフライン用ランタイムを先に用意する。回帰試験は次のコマンドで実行できる。

```sh
uv run pytest -q tests/generation/application/test_series.py tests/generation/application/test_practice_graph.py
```
