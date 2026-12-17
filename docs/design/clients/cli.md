# 入口：CLI

> **当面見送り**（[ADR 0108](../../adr/0108-web-and-mcp.md)）。以下は当時の設計案。利用者向け CLI（#152）と運用コマンドの改名は見送る。既存の運用 CLI `evertome` は維持する。

全体と入口ごとの違いは [README.md](README.md)、API の約束は [../api.md](../api.md) にある。

コマンドは 2 つに分ける。

| コマンド | 誰が | 何を | API を通すか |
| --- | --- | --- | --- |
| `textbook` | 本を作る人・スクリプト・エージェント | 本づくりの全部の操作 | 通す（入口の 1 つ） |
| `textbook-server` | サーバーを動かす人 | サーバーとワーカーを動かす・常駐の設定・openapi.json の書き出し | 通さない（サーバーそのものの道具で、入口ではない） |

今の `textbook`（serve・launchd・loop・chapter・openapi）は `textbook-server` に名前を変え、`textbook` の名前は利用者向けの新しいコマンドに渡す。名前を変えるときは、launchd の設定とワーカーが自分を呼ぶところも直す。

## 1. 誰が、何のために使うか

- 本を作る人が、ターミナルから画面と同じことをする（決まった手順をまとめて流す、結果を他の道具に渡す）
- スクリプトや CI、エージェント（Claude Code がシェルから呼ぶ）が、表ではなく JSON で結果を受け取る

## 2. できる操作の範囲

API の全部の操作。トークンの範囲は既定で read・operate。admin の操作は、admin の範囲を持つトークンを使うときだけ通る。

## 3. 一覧（コマンド）

コマンドは operation_id から作り、`evertome <資源> <動詞>` の形にそろえる。

| 資源 | コマンドの例 |
| --- | --- |
| 本 | `evertome books list`・`create --name …`・`show <本>`・`rename`・`delete` |
| 本の設定 | `evertome settings show <本>`・`set <本> --verify-code on` |
| 進行 | `evertome loop status <本>`・`start`・`stop`・`restart` |
| 要件定義 | `evertome intake show <本>`・`answer <本> --file 答え.md --wait`・`draft edit`・`resources add <ファイル>`・`commit` |
| 要件書・設計書・章 | `evertome requirements list <本>`・`documents show`・`chapters list`・`chapters check <本> <章> --wait` |
| 実行 | `evertome runs list <本>`・`show <実行>`・`spans`・`metrics`・`logs` |
| 仕上げ・修正項目 | `evertome finish show <本>`・`revisions list`・`add`・`update <項目> --status accepted`・`import-checks` |
| 台帳 | `evertome ledger list <本>`・`approve <決めごと>`・`approve-all`・`triage --wait`・`reject`・`replace-value` |
| チャット | `evertome chat show <本>`・`send <本> "…" --wait`・`accept <案>` |
| バージョンの記録・公開 | `evertome versions list <本>`・`backup set`・`backup push --wait`・`publish <本> --preview --wait` |
| 仕事・イベント | `evertome jobs show <仕事>`・`jobs cancel`・`evertome watch [<本>]`（イベントを流して出す） |
| つなぎ先 | `evertome login --server <URL>`（デバイスフローで ID 提供元にログインする）・`evertome logout`・`evertome server`（バージョンを見る） |

- 出力は、人が読む表を既定にし、`--json` で API の答えをそのまま出す（スクリプト・エージェント向け）
- 仕事を返す操作は、既定では仕事の ID を出してすぐ戻る。`--wait` で終わるまで待ち、結果を出す
- `evertome help <資源>` は openapi.json の説明から作る

## 4. ログインと鍵

- `evertome login --server <URL>` は、デバイスフロー（RFC 8628）で提供元にログインする。端末に出たコードを、ブラウザ（スマホでもよい）で入れる。リフレッシュトークンは OS のキーチェーンにしまい、つなぎ先の設定（`~/.config/textbook/config.toml`）には URL と名前だけを書く（`--profile` で切り替え）
- CI やスクリプトなど人のいない使い方は、client credentials のクライアントで取ったトークンを環境変数 `EVERTOME_TOKEN` で渡す
- `textbook-server` はログインを使わない。サーバーの機械の上で、サーバーのファイルを直接扱う

## 5. つなぎ方

- 既定のつなぎ先は `http://127.0.0.1:8765`。外からは Tailscale の名前
- どの機械からでも使えるように、`textbook` はサーバーのコードを含まない小さなパッケージにする（`uv tool install` で入れる）

## 6. 切れたとき・失敗したとき

- 終わりのコードを決める：0 うまくいった、1 使い方の誤り、2 API が断った（4xx）、3 サーバーの失敗・つながらない（5xx・通信）、4 仕事が失敗した、5 待ちきれなかった（`--wait --timeout`）
- 失敗は Problem Details の `detail` を標準エラーに出す。`--json` のときは Problem Details をそのまま出す
- `--wait` の間に切れたら、仕事の ID を出し、`evertome jobs show <仕事>` で続きを見られるようにする。利用枠を使う操作は `Idempotency-Key` を付けて、通信の失敗では自動で送り直す

## 7. 作り

```text
src/evertome/entrypoints/cli/      … 今の cli.py（textbook-server になる）
clients/python/                             … textbook（利用者向け）。別のパッケージ
├── textbook_client/   openapi.json から作った型付きの呼び出し側（openapi-python-client）
└── textbook_cli/      コマンドの定義（Typer）。生成したコードを呼ぶだけ
```

- 利用者向けの CLI は、サーバーのパッケージ（application・adapters）を import しない。import-linter で縛る
- コマンドの名前と引数は operation_id とパラメータから作り、手で 1 つずつ書かない。表の列の選び方だけを手で書く
- MCP（[mcp.md](mcp.md)）も、同じ `textbook_client` を使う

## 8. テストの方法

| 何を | 道具 |
| --- | --- |
| 呼び出し側のコードが openapi.json と合うか | CI で作り直して差を見る。pyright で型検査 |
| コマンドが動くか | 作り物の本を持つサーバーを動かし、`textbook` で一通り（本を作る→要件定義に答える→確定→Start→状態→Stop）を流す。CI で回す |
| 終わりのコードと `--json` の形 | pytest で、各コードになる場面を作って確かめる |

## 9. 未決事項

| 何を | 推奨 | 理由 |
| --- | --- | --- |
| 利用者向けの CLI をリポジトリの中で別のパッケージにするか | 同じリポジトリの `clients/python/` に置く（uv のワークスペース） | openapi.json と同じ PR で直せる。別のリポジトリにすると、ずれを CI で止めにくい |
