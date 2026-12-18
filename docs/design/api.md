# API と入口

この文書は、今の設計を表す。コードを変えた PR で一緒に直す。なぜそう決めたかは [ADR 0034](../adr/0034-one-typed-api-for-all-entrypoints.md) にある。

サーバーがすることは、すべて 1 つの型付きの API（`/api/v1`、OpenAPI 3.1）として約束する。利用者は Web 画面を使い、外部エージェントには今後 MCP を用意する（[ADR 0108](../adr/0108-web-and-mcp.md)）。どちらもこの API を通す。運用 CLI `evertome` は引き続きサーバー上で使う。入口の中に本づくりの判断は置かない。

## 1. 入口と API とワーカー

下図は当初の 5 入口の構成案。上段のデスクトップ・モバイルの専用アプリと利用者向け CLI は当面見送る。API から下の構成は共通。

```text
画面（ブラウザ）  デスクトップ（Tauri）  モバイル（Tauri）  CLI  MCP
        \               |                 |            |    /
         └──────────── API（/api/v1）── トークンと範囲を確かめる ──┘
                        |            \
              application        ワーカー（仕事）・見回り・ループ
                        \            /
                     本のフォルダ（books/）
```

- 利用枠を使う処理は、ワーカーだけが動かす。API は受け付けて、仕事（job）にして列に積んで返す（ワーカーは別のプロセスの `evertome worker`。ADR 0079）
- ワーカーの変化は、イベントとして API から全部の入口に届く
- 今後の MCP も application を直接呼ばない。守り・記録・同時に動かしたときの調整を API の 1 か所にまとめるため

## 2. 決まり

| 決まり | 中身 | 見張り |
| --- | --- | --- |
| バージョン | 入口は `/api/v1` の下。v1 の中では足す変更だけ。壊す変更は v2 を作って並べ、v1 に `Deprecation`・`Sunset`（RFC 9745・8594）を付ける | oasdiff（CI） |
| 資源と操作 | 名詞の URL。読む GET、作る POST、一部を変える PATCH、消す DELETE。CRUD に収まらない操作は `資源:動詞`（[AIP-136](https://google.aip.dev/136)） | レビュー |
| operation_id | 関数の名前（snake_case）。重ねない。今後の MCP の道具の名前の元 | Spectral・pytest |
| 型 | 送る中身と答えの全部を Pydantic の型にする（`schemas/`、知らない項目は断る）。`dict[str, Any]` を使わない。中に入れ子の自由な形も置かない（例外は、形を外が決めるもの：JSON Schema そのものの `JsonSchemaDocument`、形を分野の設定が決める要件書の中身 `RequirementsDocument`、Claude Agent SDK のメッセージそのものを返す `SessionLogEntry`、グラフごとに項目が違う実行の文脈 `Frame.context`）。状態の名前は列挙型。答えには既定値のある項目も必ず入れ、答えの型では全部の項目を必須として約束する（`json_schema_serialization_defaults_required`。application・domain の型を答えにそのまま使うときも同じ設定を付ける。既定値が null で、なければ省く項目だけは任意。答えにだけ出る型で抜けがないかは pytest が確かめる。#366）。ファイルに残した記録（実行・仕上げの報告）を返す型は、前のバージョンの記録も読めるよう、あとから足した項目に既定値を置く。書き方の決まり（名前・英語の名前・ドメイン・控えの先の URL・ログインのトークン）は型のパターンに書き、合わない値は 422 `validation_failed`（`errors` に場所、`detail` に人向けの一言）。パターンの空白は `\s` でなく `schemas/common.py` の `SPACES` で書く（`\s` は JavaScript と Python で範囲が違う） | Spectral（typed-json-request・typed-json-response）・pytest（入れ子の検査） |
| 失敗 | Problem Details（[RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)）に `code` を足す。`application/problem+json`。入口は `code` で分岐し、`detail` を人に見せる（`detail` は日本語。日本語でない画面は `code` を辞書で引く。#440、ADR 0078） | Spectral（problem-responses）・pytest |
| 言葉 | 状態・種類・グラフのような決まった言葉は ID（`status`・`source`・`graph`・`outcome`・`kind` など）で返し、日本語の名前（`*_label`）は 今後の MCP と控えのために並べて返す。画面は ID を言語ごとの辞書で引く（#440、[ADR 0078](../adr/0078-server-words-by-id-translated-on-screen.md)） | pytest（グラフの名前の英語の辞書） |
| 文 | 分野の設定や文書の作り方が組み立てる文は、持ち主が言語ごとの言い方を持つ。要件書の形は `translations` を一緒に返し、検査の結果は `problem_details`（code と値）も返す。計画の文書は `?lang=ja\|en` で見出しの言語を選ぶ。本の中身は訳さない（#460、[ADR 0081](../adr/0081-sentences-built-by-their-owner-in-each-language.md)） | pytest（要件書の形の英語の抜け） |
| 記録の文 | 記録に文で残すもの（修正項目の履歴・待つわけ・ループの知らせ）は、日本語の文と一緒に code と値（`*_code`・`*_values`）も返す。前の記録で code がないものは null（#466、[ADR 0082](../adr/0082-recorded-sentences-keep-codes.md)） | pytest |
| メモの文 | 章のメモ（章・表紙・仕上げの報告の章）は `note` と一緒に `note_code`・`note_values`（`NoteValue`：文字・数・並び・中に入ったメモ）を返す。決まった文でなければ code は null（#470、[ADR 0083](../adr/0083-node-notes-keep-codes.md)） | pytest |
| 一覧 | `?cursor=&limit=` で区切り、答えは `{items, next_cursor}`。cursor は並びの鍵を 16 進にした不透明な文字列（`^([0-9a-f]{2})*$`）で、項目が消えても続きを返せる。limit は 1〜200（既定 50）。追記だけで増えるスパン（`/runs/{run_id}/spans`）だけは、読んだ位置を cursor にし、`next_cursor` をいつも返して今ある分を読み切ったかを `has_more` で示す（limit は 1〜5000、既定 1000）。増えたことは `/events` の `run.spans_appended` で知らせ、受けた側は持っている cursor から続きを読む | Schemathesis |
| 同時に直す | 直せる資源は ETag を返す（ヘッダーと答えの `etag`。要件書の下書きは `draft_etag`）。application の `StaleError` は、どの操作でも 412 になる。PATCH・PUT と、読んだ中身を元に書き換える `:動詞`（`:change-id`・`intake:commit`・`backup:create-repository`・台帳の決めごとの `:approve`・`:reject`・`:replace-value`）は `If-Match` が必須（ループの開始・停止のような操作の指示や、選び直しを断る `change:decide` には付けない）（無ければ 422、古ければ 412 `precondition_failed`）。一覧全体に効く `:動詞`（`revisions:import-checks`・`ledger:approve-all`・`ledger:triage`）は要らない。印は資源ごと（本・設定は book.json、修正項目と決めごとは 1 項目ずつ）。設定は 1 回の PATCH でまとめて変え、1 つでも誤りがあれば何も変えない。PUT の例外はアプリのログインのトークン（`PUT /agent-login`）だけ。丸ごと置き換える秘密の値で、読んだ値をもとに直すものではないため | テスト・Schemathesis |
| 送り直し | 利用枠を使う POST は `Idempotency-Key` を受け取り、二重に動かさない | テスト |
| 長い処理 | 数秒より長い処理は `202` と `Location: /api/v1/jobs/{id}` と仕事を返す（4 節）。前に分かる問題（設定がない・If-Match が古い）は受け付ける前に 4xx で断る | テスト |
| ログイン | 外の ID 提供元のアクセストークンと範囲（5 節） | テスト |

## 3. 約束の正本と、呼び出し側のコード

- 正本はサーバーのコード（Pydantic の型）。`uv run evertome openapi` で [api/openapi.json](../../api/openapi.json) に書き出してコミットする
- TypeScript（Web 画面）は `clients/web/` で `npm run api:types` を動かし、`clients/web/src/api/schema.d.ts` を作る（openapi-typescript）。手で型を書かない
- Python（今後の MCP）の呼び出し側も openapi.json から作る
- 人が読むリファレンスは、設計資料のサイトの [API リファレンス](../site/api-reference.html)（openapi.json をそのまま描く。`scripts/build_docs_data.py` で書き出し直す）。動いているサーバーでは `/api/v1/docs` で試せる
- 型を付けていない操作は [api/spectral.json](../../api/spectral.json) の `overrides` に載っている。型を付けたら消す（消し忘れは pytest が落とす）。一覧は増やさない

## 4. 仕事（長く動く処理）とイベント

- 仕事の形：ID・種類・本・状態（queued・running・succeeded・failed・canceled）・受け付けた／始めた／終えた時刻・結果の URL・失敗（Problem Details）
- 種類（`generation/domain/jobs.py` の `JobKind`）：要件定義のターン・見積もり・設計書の書き換え、チャットのターン、LLM の採点、テスト公開・公開（`publish`）、戻す（`rollback`）、控えのリポジトリを作る（`backup_repository`）、控えを送る（`backup_push`）、台帳の振り分け（`ledger_triage`）、機械の検査の取り込み（`check_import`）。終わったら読む資源は `schemas/jobs.py` の `RESULT_PATHS`
- 仕事は結果の一言 `summary`（人が読む文。公開した URL、振り分けの報告、足した数など）を持つ。失敗は `error` に人が読む文で残す（ADR 0064）
- 同じ本で同じ列の仕事が動いていれば 409 `job_busy`。列は、要件定義（ターン・見積もり・設計書の書き換え）・チャット・LLM の採点・配布（公開・戻す・控えを作る・送る。git の同じ置き場を使う）・取り込み（台帳の振り分け・機械の検査の取り込み。どちらも修正項目を足す）。仕事は本のフォルダ（`jobs/<ID>.json`）に記録し、ワーカーが止まったら、借りていた仕事は期限の切れたところで失敗にする
- 受け付けたら 202 と `Location: /api/v1/jobs/{id}`。読むのは `GET /jobs/{id}`・`GET /jobs?book_id=&state=`、取り消すのは `POST /jobs/{id}:cancel`（終わっていれば 409 `job_finished`）。答えの `result_url` が、終わったら読みに行く資源
- 利用枠を使う POST は `Idempotency-Key` を受け取り、同じ鍵の送り直しには前の仕事を返す（二度動かさない）
- 動かす場所（#270、ADR 0079）：API は受け付けて記録し、仕事の列（`books/.server/queue/`。口は `JobQueue`）に積むだけ。別のプロセスのワーカーが列から借りて動かし、結果を記録する。借りるのはファイルの名前の付け替えで、1 つのワーカーだけが勝つ。取り消しはワーカーに頼む（待っていればすぐ、動いていればワーカーが止める）。ワーカーは回りごとに印を打ち、60 秒より古い印のワーカーが借りていた仕事は、ほかのワーカーが失敗にする。`GET /server` の `worker_running` で、動いているワーカーがいるかが分かる
- ループは仕事にしない。何日も動き、待ちと再開を繰り返すので、「進行」（`/books/{b}/loop`）と「実行」（`/books/{b}/runs`）の資源で表す
- イベントは `GET /api/v1/events?book_id=` の SSE 1 本。通し番号・種類・本の ID・小さな中身を送り、受けた側は GET で読み直す。切れたら `Last-Event-ID` で続きから。15 秒ごとに空の知らせを送る
- 種類：`book.updated`（増えた・消えたも）・`loop.changed`・`run.updated`・`run.spans_appended`・`job.updated`・`intake.updated`・`chat.updated`・`revisions.updated`・`ledger.updated`・`versions.updated`・`notification.created`・`server.updated`。中身は `EventMessage`（`data` に実行や仕事の ID）。見回りは初めて見た本の印を覚えるだけなので、それまでの変化（仕事の終わりなど）は `book.updated`（`created`）1 つにまとまる。受けた入口は、その本と待っている仕事を読み直す（ADR 0084）
- 同じ `GET /events` は、Accept が `text/event-stream` でなければ JSON（`EventPage`）で答える。`after` より後のイベントを返し、接続を保てないときに使える。入口は、まず JSON で `last_event_id` を受け取り、資源を読んでから、その番号を `after` にして SSE でつなぐ（読んだあとの変化を取りこぼさない）
- 番号は起動した時刻（ミリ秒）から数える。サーバーは新しい方から 2000 件を覚えておき、それより前から続けようとした入口（起こし直したあとも）には `resync`（全部を読み直す）を返す
- イベントの元は、本のフォルダの変化（`generation/application/events.py` の ChangeWatcher が 1 秒ごとに印を見る。印は `generation/adapters/storage/changes.py`）。ループは別のプロセスでファイルに書くので、書いた側から知らせてもらうのではなく置き場を見る。ワーカーを分けても（#270）同じ仕組みで届く。大きな規模では、書いた側が知らせを出す列（送信箱とメッセージの仲立ち）に替え、入口への形（`EventMessage`）はそのまま使う

## 5. ログインと守り

決めたことと理由は [ADR 0044](../adr/0044-sso-with-external-identity-provider.md)。

- 人を確かめるのは外の ID 提供元（OpenID Connect。Auth0 に Google のログインを入れる。設定は Terraform、[ADR 0045](../adr/0045-auth0-configured-with-terraform.md)）。サーバーは資源サーバーで、提供元が出したアクセストークン（JWT）を確かめるだけ。確かめは Authlib に任せ、署名の鍵は提供元の JWKS から取る。トークンの `aud` は API の識別子、`scope`（か `permissions`）に範囲が入る
- 範囲は read（読むだけ）・operate（本を作る操作と利用枠を使う操作）・admin（エージェントのログイン・本を消す・公開と公開の設定・控えの先）。読むだけの操作は read、状態を変える操作は operate、admin の操作は一覧で決める。操作ごとに OpenAPI の `x-required-scope` と `security` に書く。鍵なしで呼べるのは `health` と、ログインの行き来だけ。トークンがなければ 401（`WWW-Authenticate: Bearer` と、MCP 向けに資源のメタデータの場所）、範囲が足りなければ 403 `insufficient_scope`
- 入口ごとに OAuth のクライアントを登録し、流れは入口ごとの標準を使う（[clients/](clients/README.md) の 4 節）：
  - 画面：認可コード＋PKCE をサーバーが行う（BFF）。トークンはサーバーが持ち、ブラウザには HttpOnly・SameSite=Strict のクッキーだけ。クッキーで来た書き換えは、送り元（Origin）も確かめる（違えば 403 `foreign_origin`）
  - この Mac の上の画面は、提供元を通さずにクッキーを受け取る（ループバックから、127.0.0.1・localhost の名前で、中継のヘッダーがない要求だけ。2026-12-10 の本人の選択）
  - 利用者向け CLI（見送り）：デバイスフロー（RFC 8628）。リフレッシュトークンを OS のキーチェーンにしまう
  - デスクトップ・スマホの専用アプリ（見送り）：認可コード＋PKCE を OS のブラウザで（RFC 8252）。トークンは OS のキーチェーン
  - MCP（今後実装）：MCP の仕様の認可（OAuth 2.1）。`/.well-known/oauth-protected-resource`（RFC 9728）で提供元を知らせる
  - 人のいない処理（ワーカーに分けたループ。#270）：client credentials。人のログインが切れても止まらない
- 受け付ける名前（Host）は既定で 127.0.0.1 と localhost。Tailscale の名前などは `serve --allow-host` で足す。違えば 421。待ち受ける場所の既定は 127.0.0.1 だけで、外からは Tailscale で開く
- 書き換える操作は、だれが（トークンの `sub` とクライアント）・いつ・何をしたかを監査の記録に残す
- 入口のログインと、エージェントが使うアプリのログイン（`/agent-login`。claude setup-token の長期トークン）は別のもの。資源の名前で分けてある
- テストは、テスト用の署名の鍵で作った JWT と偽の提供元で行い、本物の提供元に出ない

## 6. 入口

入口ごとの設計（誰が使うか、操作の範囲、一覧、鍵、つなぎ方、失敗のときの動き、作り、テスト、未決事項）は [clients/](clients/README.md) にある。

以下は旧案を含む比較表。CLI の欄にあるコマンドの分割・改名も見送った。

| 入口 | 作り | 鍵の置き場 |
| --- | --- | --- |
| 画面 | clients/web/ の React。サーバーは静的なファイルとして配るだけ | クッキー |
| デスクトップ（見送り） | clients/app の Tauri 2 に clients/web/ を組み込む。サーバーは同梱しない | OS のキーチェーン |
| モバイル（見送り） | デスクトップと同じ Tauri の殻。できることは、状態を見る・要件定義とチャット・修正項目の採用・Start と Stop | iOS の Keychain |
| CLI（見送り） | 利用者向けは `textbook`（API を呼ぶだけ。表と `--json`、仕事には `--wait`）。運用の道具は `textbook-server` | 設定ファイル（0600）か環境変数 |
| MCP（今後実装） | `entrypoints/mcp/`。API を呼ぶだけの別のプロセスで、リモートの HTTP（`/mcp`）に出す（stdio は作らない）。読むものは MCP の資源、操作は資源ごとにまとめた道具、決まった流れはプロンプト | つなぐ側の MCP の設定（認証の形は未決） |

## 7. テストと見張り

| 防ぎたい抜け | 止める道具 | どこで |
| --- | --- | --- |
| 型・失敗の形・operation_id の書き漏れ | Spectral（[api/spectral.json](../../api/spectral.json)） | CI（api） |
| openapi.json がコードとずれている | `tests/entrypoints/api/test_openapi.py` | CI（python） |
| 実装が約束どおりの答えを返さない | Schemathesis を作り物の本で動かす（`tests/entrypoints/api/test_contract.py`。型を付けた操作を全部、1 つ 25 通り） | CI（python） |
| 前のバージョンの呼び出し側を壊す変更 | oasdiff で main の openapi.json と比べる。v1 を固めるまでは、`api-breaking` のラベルを付けた PR だけ報告に留める | CI（api） |
| 呼び出し側が古い型のまま | `npm run api:types` で作り直して差を見る。画面を型検査する。MCP は実装時に加える | CI（web ほか） |
| 入口ごとに本当に動くか | MCP の実装時に作り物の本で一通り動かす | CI |
| 手で試したい・例を残したい | Bruno の要求の集まり（[api/bruno/](../../api/bruno/)。操作ごとの要求は openapi.json から作り、`tests/scripts/test_bruno_collection.py` がずれを止める。本を作って Start するまでの流れの例つき。ADR 0085） | 手元（ずれは CI（python）） |

## 8. 今の到達点

| 中身 | 状態 |
| --- | --- |
| `/api/v1`・失敗の形・operation_id・openapi.json の書き出し・Spectral・oasdiff・TypeScript の型の自動生成 | できている（#143） |
| 型を付ける | #144（本・進行・設定）・#145（要件定義・要件書）・#146（実行・仕上げ・章）・#147（修正項目・台帳・チャット）・#148（バージョンの記録と控え・公開・アプリのログイン・サーバーの様子）で、すべての操作に型を付けた |
| 仕事・イベント・鍵 | 仕事は #149 ででき、#269 で長い処理を全部そろえ、#270 でワーカーのプロセスに移した。イベントは #150、鍵は #151 |
| 外部エージェント向け MCP | 今後実装（#153） |
| 利用者向け CLI・デスクトップ・モバイルの専用アプリ | 当面見送り（#152・#154・#155） |
| Bruno | できている（#156。api/bruno/） |
| Schemathesis | #144 で CI に入れた。型を付けた操作は自動で対象になる（ループを動かす `loop:start`・`loop:restart` だけ外す）。外に出る操作（控えを送る・公開・ログインを確かめる）は、git を手元のファイルの先だけにし（`GIT_ALLOW_PROTOCOL=file`）、ログインの確認を偽物にして叩く（#148） |

大きな規模で届かない点（仕事の列が本の置き場のファイルで、同じフォルダを見られるマシンにしかワーカーを置けない、状態が本のフォルダのファイル、使う人の区別がない、利用枠を全部の入口で共有、操作と実行のトレースがつながらない）は、[architecture/](../architecture/layers.md) とロードマップの「どこでも動く形」の段で扱う。

### 本の情報源

POST /books と PATCH /books/{book_id}/settings の sources.routes に kind、target、Web の mode または MCP の uri と tool を送る。GET 設定は未設定に null を返す。PATCH の null は変更なし。空の配列は全停止。実行中の変更は停止してから行う。

情報源の制限を有効にすると、未対応のモデル実行器・コード検証・登録外の資料群と接続先を実行前に拒否する。再開は開始時の規則との共通部分に限る。現在の本の設定は状態の照会で確認でき、実行単位の範囲は [情報源の記録](../architecture/sources.md) に残る。
