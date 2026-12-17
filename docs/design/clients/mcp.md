# 入口：MCP

> **今後実装**（[#153](https://github.com/hrt-0522/Evertome/issues/153)・[ADR 0108](../../adr/0108-web-and-mcp.md)）。以下は外部エージェント向けの設計案。`textbook-server` は旧案の仮称で、現行の運用 CLI は `evertome`。

全体と入口ごとの違いは [README.md](README.md)、API の約束は [../api.md](../api.md) にある。

## 1. 誰が、何のために使うか

Claude Code などのエージェントが、URL で Evertome につなぎ、本づくりの操作を全部行う入口。例：

- 「この本の修正項目を読んで、妥当なものを採用して」
- 「要件定義の質問に、このメモを元に答えて」
- 「全部の本の様子をまとめて」

MCP は API を呼ぶだけの薄い入口で、判断はエージェントとサーバーが持つ。

## 2. できる操作の範囲

API の全部の操作を出す。トークンの範囲は既定で read・operate。admin の操作（ログイン、本を消す、公開、控えのリポジトリを作る）は、admin の範囲を持つトークンでつないだときだけ道具の一覧に出る。範囲の外の道具は一覧に出さず、呼ばれても API が 403 で断る。

## 3. 一覧（資源・道具・プロンプト）

67 の操作を 67 の道具にはしない。道具が多いとモデルが選び間違えるため、読むものは資源、操作は資源ごとにまとめた道具にする。

**資源（読むもの）**：URI は `textbook://` で始める。

| URI | 中身 |
| --- | --- |
| `textbook://books`・`textbook://books/{b}` | 本の一覧・1 冊（進行・章・あなたの番） |
| `textbook://status` | 全部の本の状態（今の場所・待ち・あなたの番・控えと公開。`GET /status`） |
| `textbook://traces`・`textbook://books/{b}/traces/{試行}` | 仕事の単位のトレース（全部の本の一覧と、試行 1 つ） |
| `textbook://books/{b}/requirements`・`…/requirements/{バージョン}` | 要件書のバージョン |
| `textbook://books/{b}/documents/{文書}` | 設計書 |
| `textbook://books/{b}/chapters`・`…/chapters/{章}` | 章の進み具合と原稿 |
| `textbook://books/{b}/finish-report` | 仕上げの報告 |
| `textbook://books/{b}/revisions`・`…/ledger`・`…/chat` | 修正項目・台帳・会話 |
| `textbook://books/{b}/versions`・`…/versions/{v}/changes`・`…/notifications` | バージョンの記録・記録 1 件で変わった章と本文の差分（#239）・知らせ |
| `textbook://books/{b}/runs`・`…/runs/{実行}` | 実行の一覧と詳細 |
| `textbook://jobs/{仕事}` | 仕事の様子 |

**道具（操作）**：15 前後。1 つの道具が `action` で中の操作を選ぶ。

| 道具 | action | 範囲 |
| --- | --- | --- |
| `read` | 上の資源の URI を読む（資源を直接読めない相手のため） | read |
| `books` | create・rename・delete | operate（delete は admin） |
| `book_settings` | update | operate |
| `loop` | start・stop・restart | operate |
| `intake` | answer（仕事）・edit_draft・place_resource・remove_resource・commit・assess_change（仕事）・decide_change | operate |
| `chapters` | check（仕事。API は `revisions:import-checks`） | operate |
| `revisions` | add・update・set_status・import_checks・set_auto | operate |
| `ledger` | approve・approve_all・reject・replace_value・edit・triage（仕事） | operate |
| `chat` | send（仕事）・accept_proposal | operate |
| `backup` | set・push（仕事）・create_repository（仕事） | operate（create_repository は admin） |
| `publish` | publish（仕事）・rollback（仕事）・update_settings | admin |
| `runs` | spans・metrics・session_log（大きいので区切って読む） | read |
| `jobs` | get・cancel・wait（終わるか時間切れまで待つ） | read・operate |
| `agent_login` | status・save・clear・verify | admin |

- 道具の入力と出力の型は、openapi.json の型から作る（手で書かない）
- 道具の説明には「いつ使うか」と「何が起きるか（利用枠を使う、取り消せない など）」を書く。取り消せない操作には MCP の注記（destructiveHint）を付ける

**プロンプト（決まった流れ）**：`run_intake`（要件定義を進める）・`review_revisions`（修正項目を見て採用を決める）・`status_report`（全部の本の様子をまとめる。`textbook://status` を読む）。

## 4. ログインと鍵

- MCP の仕様の認可（OAuth 2.1）で守る。トークンがない要求には 401 と、資源のメタデータ（`/.well-known/oauth-protected-resource`、RFC 9728）の場所を返し、MCP のクライアント（Claude Code など）が、そこに書いた提供元でログインする
- MCP の層は、受け取ったトークンをそのまま API に渡す。API の記録には、だれが（`sub`）MCP のクライアントで何をしたかが残る。MCP の層は自分の資格情報を持たない
- 範囲は既定で read と operate。admin は、admin の範囲を持つトークンのときだけ道具の一覧に出す

## 5. つなぎ方

- リモートの HTTP（Streamable HTTP）だけを出す。手元のコマンド（stdio）は作らない
- MCP の層はサーバーの機械で別のプロセスとして動き（`textbook-server mcp`、127.0.0.1:8766）、API（127.0.0.1:8765）を呼ぶ。外へは Tailscale Serve で `https://<機械>.<tailnet>.ts.net/mcp` に出す
- Claude Code からは次のように登録する

```sh
claude mcp add --transport http textbook https://<機械>.<tailnet>.ts.net/mcp
```

つなぐと、Claude Code が提供元のログインを開く（OAuth 2.1）。

- claude.ai やスマホの Claude アプリの「コネクタ」は、Anthropic のサーバーからつなぎに来る。Tailscale の中にあるサーバーには届かないので、今の形では使えない。使うには、インターネットに出す必要がある（認可は OAuth 2.1 のままでよい。9 節）

## 6. 切れたとき・失敗したとき

- 状態はつながりごとに持たない（MCP の最新の仕様 2026-07-28 の形）。MCP の層が落ちても、つなぎ直せば続きから使える
- 長い処理は仕事の ID を返す。エージェントは `jobs` の `wait` か `get` で終わりを知る。MCP の仕事（tasks）の拡張が固まったら、それに合わせる
- API のイベント（`/events`）は、MCP の資源の変化の知らせ（`subscriptions/listen`）につなぐ。購読した資源が変われば、エージェントに知らせが届く
- 失敗は、道具の結果を誤り（isError）にし、Problem Details の `code` と `detail` を中身に入れる。エージェントが `code` を見て次の手を選べるようにする

## 7. 作り

```text
src/evertome/entrypoints/mcp/
├── server.py     MCP の公式の Python SDK で、Streamable HTTP のサーバーを作る
├── resources.py  資源の URI → API の GET
├── tools.py      道具と action → API の操作（openapi.json の operation_id で引く）
└── prompts.py    決まった流れ
```

- API は、[cli.md](cli.md) 7 節と同じ自動で作った Python の呼び出し側（`textbook_client`）で呼ぶ
- application・adapters を import しない。import-linter で縛る
- `textbook-server` の常駐の設定（launchd、のちに systemd）に MCP のプロセスを足す

## 8. テストの方法

| 何を | 道具 |
| --- | --- |
| 全部の操作が、どれかの道具か資源から届くか | pytest：openapi.json の operation_id を全部たどり、対応のない操作があれば落とす（抜けを先回りして止める） |
| 道具の入力と出力の型が openapi.json と合うか | pytest：道具の型を openapi.json の型と比べる |
| MCP として正しく話すか | MCP Inspector の CLI で、資源・道具・プロンプトの一覧と呼び出しを CI で流す |
| 一通り動くか | 作り物の本を持つサーバーに MCP の層をつなぎ、MCP のクライアント（SDK）から 本を作る→要件定義に答える→Start→状態→Stop を流す |
| 範囲 | read・operate の鍵で admin の道具が一覧に出ず、呼んでも 403 になるか |

## 9. 未決事項

| 何を | 推奨 | 理由 |
| --- | --- | --- |
| claude.ai やスマホの Claude アプリのコネクタからつなぐか | つなぎたくなったら、サーバーをインターネットに出す（認可は OAuth 2.1 のまま） | コネクタは Anthropic のサーバーから来るので、Tailscale の中には届かない。認可の作りは今のもので足りる |
