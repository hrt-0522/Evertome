# 入口：画面（ブラウザ）

全体と入口ごとの違いは [README.md](README.md)、API の約束は [../api.md](../api.md)、画面の中身の作りは [../ui.md](../ui.md) にある。

## 1. 誰が、何のために使うか

本を作る人が、机の Mac のブラウザで使う、いちばん基本の入口。要件定義から仕上げの確認・修正・公開まで、本づくりの全部をここでする。デスクトップとモバイルは、この画面を Tauri で包んだもの。

## 2. できる操作の範囲

API の全部の操作。admin の操作（エージェントのログイン、入口の鍵、本を消す、公開）も、ここから行う。admin の操作は、押す前に確かめの欄を出す。

## 3. 一覧（画面）

| 画面 | URL（`#/` の後ろ） | 主に使う資源 |
| --- | --- | --- |
| 本の一覧・新しい本・エージェントのログイン | `books` | books・agent-login・server |
| 本の概要（Start・Stop・進み具合・控えと公開） | `books/{b}` | books・loop・chapters・versions・backup・publish |
| 要件定義（会話・下書き・資料・変更の見積もり） | `books/{b}/intake` | intake・requirements・jobs |
| 設計書 | `books/{b}/docs/{doc}` | documents |
| 実行の一覧・詳細（概要・トレース・集計・役・分野） | `books/{b}/runs`・`books/{b}/runs/{run}/{tab}` | runs・spans・metrics・sessions |
| 書き出した本 | `books/{b}/outputs` | site |
| 仕上げの報告 | `books/{b}/finish` | finish-report |
| 修正項目 | `books/{b}/revise` | revisions |
| 決めごと台帳 | `books/{b}/ledger` | ledger |
| チャット欄（どの画面からも開く） | ― | chat・jobs |
| 入口の鍵の管理 | `settings/keys`（足す） | api-keys |

## 4. ログインと鍵

- この Mac で開いた画面は、鍵を入れずにクッキーを受け取る（`POST /session:local`。`web/src/api/client.ts` が 401 のときに試す）
- 外から開いた画面は、初めて開いたとき入口の鍵を 1 度入れる（`SessionGate`）。サーバーは鍵を確かめ、HttpOnly・SameSite=Strict のクッキーを返す（HTTPS のときは Secure も）。以後の要求はクッキーで通る
- 鍵の発行は、admin の鍵を持つ画面（この Mac の画面）の「入口の鍵」から
- 書き換える要求は、送り元（Origin）が受け付ける名前と合うかも確かめる（クッキーの横取りを防ぐ）
- 「HTML にトークンを埋める」作りと `/api/token` はやめた（#151）

## 5. つなぎ方

- サーバーが画面のファイル（web/ をビルドしたもの）を配る。画面は相対パスで同じサーバーの `/api/v1` を呼ぶ
- 同じ Mac では `http://127.0.0.1:8765`。外からは Tailscale の名前（`https://<機械>.<tailnet>.ts.net`）で開き、Tailscale の HTTPS 証明書を使う
- 受け付ける名前と送り元は、サーバーの設定で決める（違えば 421）

## 6. 切れたとき・失敗したとき

- 変化は `/api/v1/events`（SSE）で受け、知らせが来た資源だけ GET で読み直す。数秒おきの問い合わせはなくした（#150。受け取りは `web/src/api/useEvents.ts` の 1 本）
- 切れたら、ブラウザの EventSource が `Last-Event-ID` を付けてつなぎ直す。つなぎ直すまでの間は画面の上に「つながっていません」を出し、ボタンは押せるままにする（押した操作は API が受け付けるか断るかを決める）
- 長い処理（要件定義やチャットのターン、公開など）は、押したら仕事の帯を出し、終わりのイベントで結果を読み直す。画面を閉じても仕事は続く
- 失敗は Problem Details の `detail` を、その操作の近くに出す。`code` が `unauthenticated` なら鍵を入れ直す欄、`conflict` なら「ほかで変わりました。読み直す」を出す
- 同時に直した（412）ときは、上書きせずに、今の中身と自分の変更を並べて見せる

## 7. 作り

- web/（React・TypeScript・Vite）。型は `npm run api:types` で api/openapi.json から作った `src/api/schema.d.ts` を使い、呼び出しは openapi-fetch で型付きにする（手書きの types.ts はなくす）
- イベントの受け取りは 1 か所（`useEvents`）にまとめ、各画面は「どの資源の知らせで読み直すか」だけを書く
- 画面は、API の答えにある「状態」と「できる操作」でボタンを出し分ける。状態の移り方を画面で決め打ちしない
- ビルドしたファイルは `src/textbook_creator/entrypoints/api/static/` に置き、サーバーは書き換えずにそのまま配る

## 8. テストの方法

| 何を | 道具 |
| --- | --- |
| 型・書き方・整形・ビルド | tsc・ESLint・Prettier・Vite（CI の web） |
| 型が openapi.json と合うか | `npm run api:types` を CI で作り直して差を見る |
| 画面が動くか | Playwright で、作り物の本を持つサーバーを動かし、主な流れ（本を作る→要件定義→Start→修正項目を採用）を通す |
| 見た目 | 主な画面のスクリーンショットを Playwright で撮り、PR で見比べる |

## 9. 未決事項

なし（鍵の画面の作りは #151 で決める）。
