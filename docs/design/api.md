# API と入口

この文書は、今の設計を表す。コードを変えた PR で一緒に直す。なぜそう決めたかは [ADR 0034](../adr/0034-one-typed-api-for-all-entrypoints.md) にある。

サーバーがすることは、すべて 1 つの型付きの API（`/api/v1`、OpenAPI 3.1）として約束する。入口は 5 つ（画面・デスクトップ・モバイル・CLI・MCP）で、どれもこの API だけを使う。入口の中に本づくりの判断は置かない。

## 1. 入口と API とワーカー

```text
画面（ブラウザ）  デスクトップ（Tauri）  モバイル（Tauri）  CLI  MCP
        \               |                 |            |    /
         └──────────── API（/api/v1）── 鍵と範囲を確かめる ──┘
                        |            \
              application        ワーカー（見回り・ループ・エージェントのターン）
                        \            /
                     本のフォルダ（books/）
```

- 利用枠を使う処理は、ワーカーだけが動かす。API は受け付けて、仕事（job）にして返す
- ワーカーの変化は、イベントとして API から全部の入口に届く
- CLI と MCP も application を直接呼ばない。守り・記録・同時に動かしたときの調整を API の 1 か所にまとめるため

## 2. 決まり

| 決まり | 中身 | 見張り |
| --- | --- | --- |
| バージョン | 入口は `/api/v1` の下。v1 の中では足す変更だけ。壊す変更は v2 を作って並べ、v1 に `Deprecation`・`Sunset`（RFC 9745・8594）を付ける | oasdiff（CI） |
| 資源と操作 | 名詞の URL。読む GET、作る POST、一部を変える PATCH、消す DELETE。CRUD に収まらない操作は `資源:動詞`（[AIP-136](https://google.aip.dev/136)） | レビュー |
| operation_id | 関数の名前（snake_case）。重ねない。CLI のコマンド名と MCP の道具の名前の元 | Spectral・pytest |
| 型 | 送る中身と答えの全部を Pydantic の型にする（`schemas/`、知らない項目は断る）。`dict[str, Any]` を使わない。中に入れ子の自由な形も置かない（例外は、形を外が決めるもの：JSON Schema そのものの `JsonSchemaDocument`、形を分野の設定が決める要件書の中身 `RequirementsDocument`、Claude Agent SDK のメッセージそのものを返す `SessionLogEntry`、グラフごとに項目が違う実行の文脈 `Frame.context`）。状態の名前は列挙型。答えには既定値のある項目も必ず入れ、答えの型では全部の項目を必須として約束する（`json_schema_serialization_defaults_required`）。ファイルに残した記録（実行・仕上げの報告）を返す型は、前のバージョンの記録も読めるよう、あとから足した項目に既定値を置く。書き方の決まり（名前・英語の名前・ドメイン・控えの先の URL・ログインのトークン）は型のパターンに書き、合わない値は 422 `validation_failed`（`errors` に場所、`detail` に人向けの一言）。パターンの空白は `\s` でなく `schemas/common.py` の `SPACES` で書く（`\s` は JavaScript と Python で範囲が違う） | Spectral（typed-json-request・typed-json-response）・pytest（入れ子の検査） |
| 失敗 | Problem Details（[RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)）に `code` を足す。`application/problem+json`。入口は `code` で分岐し、`detail` を人に見せる | Spectral（problem-responses）・pytest |
| 一覧 | `?cursor=&limit=` で区切り、答えは `{items, next_cursor}`。cursor は並びの鍵を 16 進にした不透明な文字列（`^([0-9a-f]{2})*$`）で、項目が消えても続きを返せる。limit は 1〜200（既定 50）。追記だけで増えるスパン（`/runs/{run_id}/spans`）だけは、読んだ位置を cursor にし、`next_cursor` をいつも返して今ある分を読み切ったかを `has_more` で示す（limit は 1〜5000、既定 1000）。増えたことは `/events` の `run.spans_appended` で知らせ、受けた側は持っている cursor から続きを読む | Schemathesis |
| 同時に直す | 直せる資源は ETag を返す（ヘッダーと答えの `etag`。要件書の下書きは `draft_etag`）。application の `StaleError` は、どの操作でも 412 になる。PATCH・PUT と、読んだ中身を元に書き換える `:動詞`（`:change-id`・`intake:commit`・`backup:create-repository`・台帳の決めごとの `:approve`・`:reject`・`:replace-value`）は `If-Match` が必須（ループの開始・停止のような操作の指示や、選び直しを断る `change:decide` には付けない）（無ければ 422、古ければ 412 `precondition_failed`）。一覧全体に効く `:動詞`（`revisions:import-checks`・`ledger:approve-all`・`ledger:triage`）は要らない。印は資源ごと（本・設定は book.json、修正項目と決めごとは 1 項目ずつ）。設定は 1 回の PATCH でまとめて変え、1 つでも誤りがあれば何も変えない。PUT の例外はアプリのログインのトークン（`PUT /agent-login`）だけ。丸ごと置き換える秘密の値で、読んだ値をもとに直すものではないため | テスト・Schemathesis |
| 送り直し | 利用枠を使う POST は `Idempotency-Key` を受け取り、二重に動かさない | テスト |
| 長い処理 | 数秒より長い処理は `202` と `Location: /api/v1/jobs/{id}` を返す（4 節）。仕事の資源ができるまで（#149）は、要件定義のターンと見積もり直しが `202` と今の状態を返し、終わりは状態の `busy` で見る | テスト |
| ログイン | 入口ごとの鍵と範囲（5 節） | テスト |

## 3. 約束の正本と、呼び出し側のコード

- 正本はサーバーのコード（Pydantic の型）。`uv run textbook openapi` で [api/openapi.json](../../api/openapi.json) に書き出してコミットする
- TypeScript（画面・Tauri）は `web/` で `npm run api:types` を動かし、`web/src/api/schema.d.ts` を作る（openapi-typescript）。手で型を書かない
- Python（CLI・MCP）の呼び出し側も openapi.json から作る
- 人が読むリファレンスは、設計資料のサイトの [API リファレンス](../site/api-reference.html)（openapi.json をそのまま描く。`scripts/build_docs_data.py` で書き出し直す）。動いているサーバーでは `/api/v1/docs` で試せる
- 型を付けていない操作は、もうない（最後の `/token` を #151 で消し、[api/spectral.json](../../api/spectral.json) の `overrides` もなくした）。例外を足さず、新しい操作ははじめから型を付ける（増えたら pytest が落とす）

## 4. 仕事（長く動く処理）とイベント

- 仕事の形：ID・種類・本・状態（queued・running・succeeded・failed・canceled）・受け付けた／始めた／終えた時刻・結果の URL・失敗（Problem Details）
- 種類：要件定義のターン、チャットのターン、変更の見積もり、台帳の振り分け、章の機械の検査、控えのリポジトリを作る、控えを送る、公開
- 同じ本で同じ列の仕事が動いていれば 409 `job_busy`。列は、要件定義（ターン・見積もり・設計書の書き換え）とチャット。仕事は本のフォルダ（`jobs/<ID>.json`）に記録し、サーバーが落ちたら途中の仕事は起動時に失敗にする
- 受け付けたら 202 と `Location: /api/v1/jobs/{id}`。読むのは `GET /jobs/{id}`・`GET /jobs?book_id=&state=`、取り消すのは `POST /jobs/{id}:cancel`（終わっていれば 409 `job_finished`）。答えの `result_url` が、終わったら読みに行く資源
- 利用枠を使う POST は `Idempotency-Key` を受け取り、同じ鍵の送り直しには前の仕事を返す（二度動かさない）
- 今の到達点（#149）：要件定義のターン・見積もり・設計書の書き換えが仕事。チャットのターンも仕事として記録するが、答えの形はまだ変えていない。ほかの処理は #269、ワーカーのプロセスに移すのは #270
- ループは仕事にしない。何日も動き、待ちと再開を繰り返すので、「進行」（`/books/{b}/loop`）と「実行」（`/books/{b}/runs`）の資源で表す
- イベントは `GET /api/v1/events?book_id=` の SSE 1 本。通し番号・種類・本の ID・小さな中身を送り、受けた側は GET で読み直す。切れたら `Last-Event-ID` で続きから。15 秒ごとに空の知らせを送る
- 種類：`book.updated`（増えた・消えたも）・`loop.changed`・`run.updated`・`run.spans_appended`・`job.updated`・`intake.updated`・`chat.updated`・`revisions.updated`・`ledger.updated`・`versions.updated`・`notification.created`・`server.updated`。中身は `EventMessage`（`data` に実行や仕事の ID）
- 同じ `GET /events` は、Accept が `text/event-stream` でなければ JSON（`EventPage`）で答える。`after` より後のイベントを返し、流しっぱなしにできない CLI・MCP が使う。入口は、まず JSON で `last_event_id` を受け取り、資源を読んでから、その番号を `after` にして SSE でつなぐ（読んだあとの変化を取りこぼさない）
- 番号は起動した時刻（ミリ秒）から数える。サーバーは新しい方から 2000 件を覚えておき、それより前から続けようとした入口（起こし直したあとも）には `resync`（全部を読み直す）を返す
- イベントの元は、本のフォルダの変化（`application/events.py` の ChangeWatcher が 1 秒ごとに印を見る。印は `adapters/storage/changes.py`）。ループは別のプロセスでファイルに書くので、書いた側から知らせてもらうのではなく置き場を見る。ワーカーを分けても（#270）同じ仕組みで届く。大きな規模では、書いた側が知らせを出す列（送信箱とメッセージの仲立ち）に替え、入口への形（`EventMessage`）はそのまま使う

## 5. ログインと守り

- 鍵は入口ごとに発行する（名前・入口の種類・範囲・期限・最後に使った時刻）。値は `tck_<ID>_<秘密>` で、発行したときに 1 回だけ返す。サーバーには秘密の SHA-256 だけを残す（`books/.server/api-keys.json`、0600）。操作は `/api-keys`（一覧・発行・取り消し、admin）
- 範囲は read（読むだけ）・operate（本を作る操作と利用枠を使う操作）・admin（入口の鍵・アプリのログイン・本を消す・公開と公開の設定・控えの先）。読むだけの操作は read、状態を変える操作は operate、admin の操作は `entrypoints/api/security.py` の `ADMIN_OPERATIONS`。操作ごとに OpenAPI の `x-required-scope` と `security` に書く。鍵なしで呼べるのは `health` と画面のログインだけ。MCP の鍵は既定で read と operate
- Tauri・CLI・MCP は `Authorization: Bearer`。画面は鍵を一度入れると（`POST /session`）HttpOnly・SameSite=Strict のクッキーを受け取る。クッキーで来た、状態を変える要求は、送り元（Origin）が受け付ける名前のものでなければ 403 `foreign_origin`
- この Mac の上の画面（ループバックから、127.0.0.1・localhost の名前で、中継のヘッダーなし）は、鍵を入れずに `POST /session:local` でクッキーを受け取る（この Mac の画面専用の鍵を 1 つだけ持ち、渡すたびに秘密を替える。30 日で切れる）。外から開いた画面は、401 のとき鍵を入れる画面を出す。Tailscale serve などの中継を通った要求は、この Mac の上からとはみなさない
- 受け付ける名前（Host）は、既定で 127.0.0.1 と localhost。Tailscale の名前などは `serve --allow-host <名前>` で足す。違えば 421。待ち受ける場所の既定は 127.0.0.1 だけで、外からは Tailscale で開く
- 書き換える操作は、どの鍵が・いつ・何をしたか（方法・道・答えの番号）を `books/.server/audit.jsonl` に記録する
- 入口の鍵と、エージェントが使うアプリのログイン（`/agent-login`。claude setup-token の長期トークン）は別のもの。資源の名前で分けてある
- 大きな規模では、鍵を発行する役を OpenID Connect に替える。範囲の名前はそのまま使う。ネットワーク越しの MCP は OAuth 2.1
- SSO（OpenID Connect などで「人」を確かめる仕組み）を今は使わない理由：使う人は 1 人で、入口は Tailscale の中だけ。確かめたいのは「どの人か」より「どのプログラム（画面・CLI・MCP）か」で、プログラムは SSO のログイン画面を通れないので、SSO を入れても CLI・MCP には鍵（個人用のアクセストークン）が要る。SSO は後から足せる形にしてある：確かめる口は `deps.authenticate` 1 か所で、答えは「鍵（だれの・どの範囲か）」。SSO を足すときは、画面のログイン（`POST /session`）を OIDC のログインに替え、確かめた人ごとに鍵を発行する（鍵の記録に持ち主を足す）。範囲（read・operate・admin）と、操作ごとの要る範囲はそのまま使う

## 6. 入口

入口ごとの設計（誰が使うか、操作の範囲、一覧、鍵、つなぎ方、失敗のときの動き、作り、テスト、未決事項）は [clients/](clients/README.md) にある。

| 入口 | 作り | 鍵の置き場 |
| --- | --- | --- |
| 画面 | web/ の React。サーバーは静的なファイルとして配るだけ | クッキー |
| デスクトップ | apps/desktop の Tauri 2 に web/ を組み込む。サーバーは同梱しない | OS のキーチェーン |
| モバイル | デスクトップと同じ Tauri の殻。できることは、状態を見る・要件定義とチャット・修正項目の採用・Start と Stop | iOS の Keychain |
| CLI | 利用者向けは `textbook`（API を呼ぶだけ。表と `--json`、仕事には `--wait`）。運用の道具は `textbook-server` | 設定ファイル（0600）か環境変数 |
| MCP | `entrypoints/mcp/`。API を呼ぶだけの別のプロセスで、リモートの HTTP（`/mcp`）に出す（stdio は作らない）。読むものは MCP の資源、操作は資源ごとにまとめた道具、決まった流れはプロンプト | つなぐ側の MCP の設定（認証の形は未決） |

## 7. テストと見張り

| 防ぎたい抜け | 止める道具 | どこで |
| --- | --- | --- |
| 型・失敗の形・operation_id の書き漏れ | Spectral（[api/spectral.json](../../api/spectral.json)） | CI（api） |
| openapi.json がコードとずれている | `tests/entrypoints/api/test_openapi.py` | CI（python） |
| 実装が約束どおりの答えを返さない | Schemathesis を作り物の本で動かす（`tests/entrypoints/api/test_contract.py`。型を付けた操作を全部、1 つ 25 通り） | CI（python） |
| 前のバージョンの呼び出し側を壊す変更 | oasdiff で main の openapi.json と比べる。v1 を固めるまでは、`api-breaking` のラベルを付けた PR だけ報告に留める | CI（api） |
| 呼び出し側が古い型のまま | `npm run api:types` で作り直して差を見る。画面・CLI・MCP を型検査する | CI（web ほか） |
| 入口ごとに本当に動くか | CLI と MCP から作り物の本で一通り動かす | CI |
| 手で試したい・例を残したい | Bruno の要求の集まり（リポジトリに置く） | 手元 |

## 8. 今の到達点

| 中身 | 状態 |
| --- | --- |
| `/api/v1`・失敗の形・operation_id・openapi.json の書き出し・Spectral・oasdiff・TypeScript の型の自動生成 | できている（#143） |
| 型を付ける | #144（本・進行・設定）・#145（要件定義・要件書）・#146（実行・仕上げ・章）・#147（修正項目・台帳・チャット）・#148（バージョンの記録と控え・公開・アプリのログイン・サーバーの様子）で、すべての操作に型を付けた |
| 仕事・イベント・鍵 | 仕事は #149 でできた（残りの処理は #269、ワーカーへの移し替えは #270）。イベントは #150、鍵は #151 |
| CLI・MCP・デスクトップ・モバイル・Bruno | #152・#153・#154・#155・#156 |
| Schemathesis | #144 で CI に入れた。型を付けた操作は自動で対象になる（ループを動かす `loop:start`・`loop:restart` だけ外す）。外に出る操作（控えを送る・公開・ログインを確かめる）は、git を手元のファイルの先だけにし（`GIT_ALLOW_PROTOCOL=file`）、ログインの確認を偽物にして叩く（#148） |

大きな規模で届かない点（API とワーカーが同じプロセス、状態が本のフォルダのファイル、使う人の区別がない、利用枠を全部の入口で共有、操作と実行のトレースがつながらない）は、[architecture/](../architecture/layers.md) とロードマップの「どこでも動く形」の段で扱う。
