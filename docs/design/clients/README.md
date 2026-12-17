# 入口（クライアント）

この文書は、今の設計を表す。コードを変えた PR で一緒に直す。API の約束そのもの（バージョン・型・失敗の形・仕事・イベント・ログイン）は [../api.md](../api.md)、なぜ 1 つの API にまとめたかは [ADR 0034](../../adr/0034-one-typed-api-for-all-entrypoints.md) にある。

## 現在の方針（[ADR 0108](../../adr/0108-web-and-mcp.md)）

| 誰が使うか | 使うもの | 状態 |
| --- | --- | --- |
| 本を作る人 | [Web ブラウザ](web.md)（`clients/web/`） | 提供中。利用者の操作はここに絞る |
| サーバーの運用者 | 運用 CLI `evertome` | 維持。サーバー上で直接動く |
| 外部エージェント | [MCP](mcp.md) | 今後実装（#153）。Web と同じ `/api/v1` を通す |

[デスクトップ](desktop.md)・[モバイル](mobile.md)の専用アプリと[利用者向け CLI](cli.md) は当面見送る。運用 CLI の改名も行わない。

## 以前の設計案（1・2 節）

当時の構成、コマンド名、進捗をそのまま残す。[変更前の設計文書一式](https://github.com/hrt-0522/Evertome/tree/927e8962627094cc8f36be7fd3667f549073aecb/docs)も参照できる。

<details>
<summary>旧案の構成図・置き場・比較表を開く</summary>

Evertome には 5 つの入口がある。どれも `/api/v1` だけを呼び、本づくりの判断を持たない。入口ごとに違うのは「誰が、どこから、何のために使うか」と、それに合わせた見せ方・ログインの流れとトークンのしまい方・切れたときの動きだけ。

## 1. 全体

```text
 人（机）            人（外出先）        人（ターミナル）     エージェント（Claude）
   |                    |                   |                    |
 画面 / デスクトップ    モバイル            textbook             MCP（/mcp）
 （clients/web）       （同じ Tauri の殻）   （Python）           （Python）
   |  クッキー / PKCE   |  PKCE              |  デバイスフロー     |  OAuth 2.1（read・operate）
   └──────────────┬─────┴────────────────────┴────────────────────┘
                  |  /api/v1（OpenAPI 3.1 から作った呼び出し側のコード）
                  |  /api/v1/events（SSE 1 本）
              サーバー（API とワーカー。Mac、のちに EC2）
                  |
           運用の道具 textbook-server（サーバーの上で直接動く。入口ではない）
```

### 置き場（[ADR 0093](../../adr/0093-clients-folder.md)）

クライアントは同じリポジトリの `clients/` の下に置く。サーバーは `src/evertome/`。両方をつなぐのは `api/openapi.json` だけ。

```text
src/evertome/      サーバー（API・MCP・ワーカー・運用のコマンド）
api/openapi.json   クライアントとサーバーの約束
clients/
├── web/           画面（ビルドは clients/web/dist。git に入れない）
├── app/           Tauri（デスクトップとモバイルで 1 つ。#154・#155）
└── python/        呼び出し側の部品と、利用者向けの CLI（#152）
```

clients/ の下は、サーバーのフォルダ（`src/evertome`）を名指ししない（読まない・書き出さない）。`tests/test_client_layout.py` が確かめる。MCP は、Claude などがつなぎに来るサーバーの窓口なので、サーバーに置く。

## 2. 入口ごとの違い

| | [画面](web.md) | [デスクトップ](desktop.md) | [モバイル](mobile.md) | [CLI](cli.md) | [MCP](mcp.md) |
| --- | --- | --- | --- | --- | --- |
| 使う人 | 本を作る人 | 本を作る人 | 本を作る人（外出先） | 本を作る人・スクリプト | Claude などのエージェント |
| できる操作 | 全部 | 全部（画面と同じ） | 見る・要件定義とチャット・修正項目の採用・Start と Stop | 全部 | 全部（範囲の中で） |
| 作り | clients/web/（React・Vite） | clients/app/（Tauri 2 に clients/web/ を組み込む。サーバーは同梱しない） | clients/app/ と同じ殻（iOS・Android） | clients/python/（`evertome` の利用者向けのコマンド） | `entrypoints/mcp/`（Python、サーバーの機械で動く別のプロセス。リモートの HTTP で `/mcp` に出す） |
| 呼び出し側のコード | openapi-typescript | 画面と同じ | 画面と同じ | openapi.json から作る Python | CLI と同じ |
| 既定の範囲 | read・operate・admin | read・operate・admin | read・operate | read・operate（admin は明示） | read・operate |
| ログインの流れ（[ADR 0044](../../adr/0044-sso-with-external-identity-provider.md)） | 認可コード＋PKCE をサーバーが行い、クッキー（この Mac の画面は提供元なし） | OS のブラウザで認可コード＋PKCE、トークンはキーチェーン | デスクトップと同じ（Keychain・Keystore） | デバイスフロー、トークンはキーチェーン（無人は client credentials） | MCP の仕様の OAuth 2.1 |
| 変化の受け取り | `/events` | `/events` | 前にいる間だけ `/events` | `--wait`・`evertome watch` | MCP の `subscriptions/listen` に橋渡し |
| 状態 | 作り直し中（#144〜#151） | まだ（#154） | まだ（#155） | まだ（#152） | まだ（#153） |

</details>

## 3. 共通の決まり

- **呼び出し側のコードは自動で作る**：手で型や URL を書かない。api/openapi.json が変われば、全部の入口の型検査が落ちる
- **判断はサーバー**：入口は「何を押せるか」を API の答え（状態と、できる操作）で決める。入口の中で状態の移り方を決め打ちしない
- **失敗は `code` で分ける**：Problem Details の `code` で分岐し、`detail` を人に見せる。知らない `code` は「サーバーの失敗」として `detail` をそのまま出す
- **長い処理は仕事**：202 で仕事の ID を受け取り、イベントか `GET /jobs/{id}` で終わりを知る。入口の中で数秒おきに問い合わせない
- **送り直しは安全に**：利用枠を使う操作には `Idempotency-Key` を付ける。通信が切れたら同じ鍵で送り直す
- **バージョンを確かめる**：起動時に `GET /server` で API のバージョンを見て、合わなければ更新を促す
- **つなぎ方**：既定はサーバーと同じ機械（127.0.0.1）。外からは Tailscale の名前でつなぐ。インターネットにそのまま出さない
- **テスト**：どの入口も、作り物の本（偽物のエージェント）を持つサーバーに向けて一通り動かすテストを CI で回す

## 4. 入口ごとの文書の目次

どの文書も同じ順に書く。

1. 誰が、何のために使うか
2. できる操作の範囲
3. 一覧（画面・コマンド・道具）
4. ログインと鍵
5. つなぎ方
6. 切れたとき・失敗したとき
7. 作り
8. テストの方法
9. 未決事項
