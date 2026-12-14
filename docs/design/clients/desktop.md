# 入口：デスクトップ（Tauri）

全体と入口ごとの違いは [README.md](README.md)、API の約束は [../api.md](../api.md) にある。画面の中身は [web.md](web.md) と同じ。

## 1. 誰が、何のために使うか

本を作る人が、ブラウザのタブではなく 1 つのアプリとして使う入口。中身は画面と同じで、違うのは次の 3 つだけ。

- サーバーの場所を覚えておき、どの機械からも同じアプリでつなげる（Mac のサーバー、のちに EC2）
- 鍵を OS のキーチェーンにしまう
- Dock・メニュー・ショートカットなど、アプリとしての使い勝手

## 2. できる操作の範囲

画面と同じく API の全部の操作。トークンの範囲は既定で read・operate・admin。

## 3. 一覧（画面）

[web.md](web.md) 3 節と同じ画面に、アプリだけのものを足す。

| もの | 中身 |
| --- | --- |
| つなぎ先の設定 | サーバーの URL と鍵を入れる。初めての起動で出す。いくつか覚えて切り替えられる（Mac・EC2） |
| メニュー | 本を開く、Start・Stop、つなぎ先の切り替え、更新を確かめる |
| 更新 | アプリの新しいバージョンを知らせて入れる |

## 4. ログインと鍵

- つなぎ先を入れると、OS のブラウザで提供元にログインし（認可コード＋PKCE、RFC 8252）、アプリに戻る。戻り先はアプリ専用の URL の形か、ループバックの一時のポート
- トークンは OS のキーチェーン（macOS の Keychain、Windows の資格情報マネージャー、Linux の Secret Service）にしまう。Rust の keyring クレートを Tauri のコマンドから呼ぶ。画面側（JavaScript）はトークンを読めない
- 要求は Rust 側で `Authorization: Bearer` を付けて送る（画面のコードにトークンを渡さない）
- ログインが切れた（`unauthenticated`）ときは、リフレッシュトークンで取り直し、それも切れていればログインを出す

## 5. つなぎ方

- サーバーは同梱しない。アプリは、別に動いているサーバーにつなぐだけ
- 同じ Mac なら `http://127.0.0.1:8765`、外からは Tailscale の名前
- 画面のファイルはアプリに組み込む（サーバーから読み込まない）。画面の場所はふつうのパス（[../ui.md](../ui.md) 4 節）なので、アプリの中で知らないパスにも index.html を返すかを #154 で確かめる。返せなければ、アプリの中だけ TanStack Router のハッシュの履歴（createHashHistory）に替える（URL の形は同じ）。アプリのバージョンと API のバージョンがずれうるので、起動時とつなぎ直したときに `GET /server` で API のバージョンを確かめ、合わなければアプリの更新を促す
- アプリから API への要求は、Rust 側の HTTP（tauri-plugin-http）で送る。ブラウザの送り元の決まり（CORS）に頼らないため、サーバーに CORS の穴を開けない

## 6. 切れたとき・失敗したとき

- サーバーにつながらないときは、つなぎ先と最後に見た時刻を出し、つなぎ直しを続ける。手元に本のデータは持たない（読むだけの写しも作らない）
- イベントは Rust 側で `/events` を受け、画面にそのまま渡す。切れたら `Last-Event-ID` で続きから
- そのほかの失敗の見せ方は [web.md](web.md) 6 節と同じ

## 7. 作り

```text
clients/app/
├── src-tauri/        Rust：窓・メニュー・キーチェーン・HTTP とイベントの中継・更新
│   ├── tauri.conf.json   frontendDist は ../web/dist
│   └── capabilities/     画面に許すコマンドだけを書く
└── package.json      clients/web/ をビルドしてから Tauri をビルドする
```

- Tauri 2 の最新の安定バージョン（2.11 系）。デスクトップとモバイルは同じ src-tauri から作る
- clients/web/ のコードは分けない。デスクトップかどうかは、API を呼ぶ層（ブラウザの fetch か、Tauri の中継か）だけで切り替える
- 配る：macOS は Developer ID で署名し、公証（notarization）を通す。Apple Developer Program（年額）が要る。更新は tauri-plugin-updater で、署名した更新の一覧を GitHub Releases に置く

## 8. テストの方法

| 何を | 道具 |
| --- | --- |
| Rust の型・書き方 | cargo clippy・cargo test（CI） |
| 画面 | web.md と同じ Playwright のテスト（中身が同じため） |
| アプリとして動くか | tauri-driver（WebDriver）で起動し、つなぎ先の設定→本の一覧→Start までを通す。まずは Linux の CI で、macOS は手で確かめる |
| 鍵がキーチェーンに入り、画面から読めないか | Rust の単体テストと、手での確かめ |

## 9. 未決事項

| 何を | 推奨 | 理由 |
| --- | --- | --- |
| Windows・Linux 向けにも配るか | 作りは 3 つとも通るようにし、配るのは macOS だけ | 使う機械は Mac。CI で Linux バージョンをビルドしておけば、あとで配るのは簡単 |
| Apple Developer Program に入るか | モバイル（iOS）を作るときに入る。それまでは署名なしの手元のビルドで使う | 年額がかかる。デスクトップだけなら署名なしでも自分の Mac では動く |
