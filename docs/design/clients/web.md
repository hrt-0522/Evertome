# 入口：画面（ブラウザ）

全体と入口ごとの違いは [README.md](README.md)、API の約束は [../api.md](../api.md)、画面の中身の作りは [../ui.md](../ui.md) にある。

## 1. 誰が、何のために使うか

本を作る人が、机の Mac のブラウザで使う、利用者向けの唯一の入口。要件定義から仕上げの確認・修正・公開まで、本づくりの全部をここでする。デスクトップとモバイルでこの画面を Tauri で包む案は当面見送る（[ADR 0108](../../adr/0108-web-and-mcp.md)）。

## 2. できる操作の範囲

API の全部の操作。admin の操作（エージェントのログイン、本を消す、公開）も、ここから行う。admin の操作は、押す前に確かめの欄を出す。

## 3. 一覧（画面）

案内の 2 段・ページの型・URL の決まりの正本は [../ui.md](../ui.md) の 2〜4 節（[ADR 0048](../../adr/0048-two-level-navigation-and-path-urls.md)）。ここには、画面ごとに主に使う API の資源を書く。URL はふつうのパス（#353）。前の `#/books/...` の URL は、開いたときに新しいパスへ置き換える（`clients/web/src/lib/router.ts` の `legacyHashToPath`）。サーバーは `/api/`・`/assets/`・`/.well-known/` 以外のパスに画面の index.html を返す。まだないページ（品質と費用・評価）は、作る Issue で足す。

| 画面 | URL | 主に使う資源 |
| --- | --- | --- |
| Console Home（#515） | `/` | books・status・traces・usage/daily（[ADR 0100](../../adr/0100-console-home.md)・[0104](../../adr/0104-costs-from-daily-usage.md)） |
| 基盤のトップ（#514） | `/generation`・`/evaluation`・`/observability`・`/delivery` | books・status・traces・usage/daily（[ADR 0102](../../adr/0102-platform-summaries.md)） |
| 本の一覧・新しい本 | `/books`・`/books/new` | books |
| 状態（#379） | `/status?wait=` | status（本ごとの行とあなたの番、控えと公開。決め方はサーバー）・events |
| トレース（本を選ばなければ全部の本。#349・#380） | `/traces?book={b}&chapter=&role=&result=&since=&until=`・`/traces/{trace}?book={b}` | traces（全部の本は `GET /traces`）・chapters の周の判定・sessions |
| 品質と費用（まだない。#382） | `/quality` | metrics |
| 評価（まだない） | `/evaluations` | 評価の基盤 |
| ユーザーガイド | `/guide`・`/guide/{page}` | 同梱の使い方（`/manual/<場所>`） |
| 設定（エージェントのログイン・公開の設定・サーバー） | `/settings` | agent-login・publish-settings・server |
| 本の概要（ループの図・あなたの番・Start・Stop） | `/books/{b}` | books（あなたの番は `your_turn`）・loop・runs の今のノード |
| 要件定義（会話・下書き・資料・変更の見積もり） | `/books/{b}/requirements` | intake・requirements・jobs |
| 設計書 | `/books/{b}/documents/{doc}` | documents |
| 章 | `/books/{b}/chapters`・`/books/{b}/chapters/{chapter}/{tab}` | chapters（トレースのタブを足すとき spans） |
| 実行 | `/books/{b}/runs`・`/books/{b}/runs/{run}/{tab}` | runs・spans・metrics・sessions |
| 仕上げの報告 | `/books/{b}/finish` | finish-report |
| 修正項目 | `/books/{b}/revisions` | revisions・jobs |
| 決めごと台帳 | `/books/{b}/ledger` | ledger・jobs |
| 参照したリンク | `/books/{b}/links` | links |
| 成果物（読む・書き出し） | `/books/{b}/outputs` | site |
| 採点 | `/books/{b}/scores` | evaluations・jobs |
| 公開（公開の先と、テスト公開・公開の 2 枚のカード・戻す。[ADR 0105](../../adr/0105-releases-only-publishes-in-two-target-cards.md)） | `/books/{b}/releases` | publish・deployments・publish-conditions・jobs |
| 変更の記録（#239） | `/books/{b}/changes?version=` | versions・versions/{v}/changes・versions/{v}/chapters/{c}/diff・deployments（公開の印） |
| 本の設定（名前・コードの検証・データの置き場・控え・本を消す） | `/books/{b}/settings` | books・backup |
| チャット欄（どの画面からも開く） | ― | chat・jobs |

## 4. ログインと鍵

- ログインは外の ID 提供元に任せる（[ADR 0044](../../adr/0044-sso-with-external-identity-provider.md)）。外から開いた画面は、提供元のログインに飛び、戻ってくるとサーバーがクッキーを返す（認可コード＋PKCE をサーバーが行う BFF。トークンはサーバーが持ち、ブラウザには HttpOnly・SameSite=Strict のクッキーだけ。HTTPS のときは Secure も）
- 流れ：「ログイン」で `GET /api/v1/session:login` に行く → サーバーが state と PKCE の値を作り、state を短いクッキー（SameSite=Lax、10 分）にも持たせて提供元に飛ばす → 提供元から `GET /api/v1/session:callback` に戻る → state をクッキー・サーバーの控えと照らし（1 回だけ使える）、コードをトークンに替え、アクセストークンを確かめてセッションのクッキーを返し、開いていた場所（画面の中の場所だけ）に戻す。失敗は `/?login_error=<理由>` に戻して画面に出す
- アクセストークンの期限が来たら、サーバーがリフレッシュトークンで取り直す（使うたびに入れ替わる）。取り直せなければ（提供元で取り消した・切れた）セッションを終え、画面はログインを出す
- ログアウトは `GET /api/v1/session:logout`。セッションを終え、提供元の側のログインも終える（OpenID Connect の end_session_endpoint）
- この 3 つはブラウザが行き来する場所で、JSON の操作ではないので OpenAPI には載せない
- この Mac で開いた画面は、提供元を通さずにクッキーを受け取る（2026-12-10 の本人の選択）
- 書き換える要求は、送り元（Origin）が受け付ける名前と合うかも確かめる（クッキーの横取りを防ぐ）
- 「HTML にトークンを埋める」作りと `/api/token` はやめる（#151）

## 5. つなぎ方

- サーバーが画面のファイル（clients/web/ をビルドしたもの）を配る。画面は相対パスで同じサーバーの `/api/v1` を呼ぶ
- 同じ Mac では `http://127.0.0.1:8765`。外からは Tailscale の名前（`https://<機械>.<tailnet>.ts.net`）で開き、Tailscale の HTTPS 証明書を使う
- 受け付ける名前と送り元は、サーバーの設定で決める（違えば 421）

## 6. 切れたとき・失敗したとき

- 変化は `/api/v1/events`（SSE）で受け、知らせが来た資源の控えだけ読み直す。数秒おきの問い合わせはなくした（#150。受け取りは `clients/web/src/api/useEvents.ts` の 1 本。知らせの種類ごとに読み直す控えは `clients/web/src/api/queries.ts` の表。続けて来た知らせは 300 ミリ秒まとめ、同じ控えは 1 回だけ読み直す。初めて見えた本の知らせでは、その本の控えを全部と待っている仕事を読み直す。ADR 0084）。例外は LLM の採点で、終わりの知らせがないので、動いているあいだだけ数秒おきに読む
- 切れたら、ブラウザの EventSource が `Last-Event-ID` を付けてつなぎ直す。つなぎ直すまでの間は画面の上に「つながっていません」を出し、ボタンは押せるままにする（押した操作は API が受け付けるか断るかを決める）
- 長い処理（要件定義やチャットのターン、公開・戻す、控えを作る・送る、台帳の振り分け、機械の検査の取り込み）は仕事（202）。押したら動いている印を出し、`useAwaitJob`（`clients/web/src/api/hooks.ts`）で仕事が終わるのを待つ。待つのは仕事が進んだ知らせ（`job.updated`）で、数秒おきには読まない。終わったら仕事の `summary`（結果の一言。中の URL はリンクにする）か `error` を出し、結果の資源を読み直す（#269、ADR 0064）。画面を閉じても仕事は続く
- 失敗は Problem Details の `detail` を、その操作の近くに出す。`code` が `unauthenticated` ならログインし直す案内、`conflict` なら「ほかで変わりました。読み直す」を出す
- 同時に直した（412）ときは、上書きせずに、今の中身と自分の変更を並べて見せる

## 7. 作り

- 土台は既製のものに任せる（[ADR 0049](../../adr/0049-standard-web-foundation-libraries.md)）：データの取得と控えは TanStack Query、画面の場所は TanStack Router、部品は shadcn/ui（Base UI。見た目の決まりと部品は [components.md](../components.md)）、表は TanStack Table、入力は React Hook Form＋Zod。本の見せ方（ループの図・トレース）は自作
- 画面の言葉は react-i18next（`clients/web/src/i18n/`）。辞書は言語ごとの TypeScript（`locales/ja.ts` が正本、`en.ts` は同じ形を型で強いる）で、`useTranslation()` の `t("…")` で引く。初めの言語はブラウザの言語、Settings で選ぶとこのブラウザに覚える。場所の名前は訳さず `lib/router.ts` の英語の定数。訳し終えたファイルは `i18n.test.ts` の一覧に足し、日本語の直書きが残ると落ちる（[ADR 0074](../../adr/0074-react-i18next-with-typed-dictionaries.md)）
- 画面の場所は TanStack Router（`clients/web/src/routes.tsx` にルートの木、`clients/web/src/lib/router.ts` にリンクの作り方・パンくず・前の URL の読み替え）。リンクは `<Link {...runLink(...)}>` のように型付きで作り、`<a href>` で画面の中へ飛ばない（ページを読み込み直してしまう）
- clients/web/（React・TypeScript・Vite）。型は `npm run api:types` で api/openapi.json から作った `src/api/schema.d.ts` だけ。`src/api/models.ts` はその型に名前を付けるだけで、形を手で書かない（`models.test.ts` が確かめる）。答えの形の決まりは [api.md](../api.md) の「型」
- 呼び出しは openapi-fetch（`src/api/http.ts`）で、道と引数と答えが型付き。失敗は Problem Details から `ApiError` にし、401 ならこの Mac の画面のセッションを作り直して 1 回だけやり直す。`src/api/client.ts` は操作ごとの関数（`api.*`）を並べる
- 読む資源は TanStack Query で控える（`src/api/hooks.ts` の `useBooks`・`useRevisions` など。鍵は `src/api/queries.ts` の `queryKeys`、本の中の資源は `["book", 本, 資源]`）。控えは時間では古くせず、知らせで読み直す。操作の答えが資源の新しい形なら `useStore` で控えに入れ、ほかの資源に響くなら `useInvalidate` で読み直させる。バージョンの記録のように区切って読むものは無限の一覧（`useVersions`）
- 例外：実行 1 つのスパンは追記だけの流れなので、`useRunData` が前回の位置から先だけを読んでつなげる（控えに入れると全部を読み直してしまう）
- イベントの受け取りは 1 か所（`useEvents`）にまとめ、知らせから控えへの対応は `queries.ts` の表だけに書く。各画面は読み直しを書かない
- 画面は、API の答えにある「状態」と「できる操作」でボタンを出し分ける。状態の移り方を画面で決め打ちしない
- ビルドしたファイルは自分のフォルダの `clients/web/dist/` に置き、サーバーのフォルダには書き出さない（[ADR 0093](../../adr/0093-clients-folder.md)）。git には入れず、CI が Release `web-builds` に `web-<clients/web の木のハッシュ>.tar.gz` として添付する（[ADR 0090](../../adr/0090-web-build-out-of-git.md)）
- サーバーは、手元のビルド（`clients/web/dist`）があればそれを、なければ起動するときに印（`static/.source-id`）を比べて Release から受け取り `src/evertome/entrypoints/api/static/` に入れたものを、書き換えずにそのまま配る

## 8. テストの方法

| 何を | 道具 |
| --- | --- |
| 型・書き方・整形・ビルド | tsc・ESLint・Prettier・Vite（CI の web） |
| 型が openapi.json と合うか | `npm run api:types` を CI で作り直して差を見る |
| 画面の中の決まり（URL・知らせと控えの対応・型の名前） | Vitest（`clients/web/src/**/*.test.ts(x)`。`npm run test`、`npm run check` に入っている） |
| 部品 | Vitest＋Testing Library＋jsdom と axe（`clients/web/src/components/ui/kit.test.tsx`。[components.md](../components.md) 4 節） |
| 画面が動くか | Playwright（`tests/entrypoints/api/test_screen_*.py`。pytest の中で、作り物の本を持つサーバーを動かして画面を操作する。Chromium がなければ飛ばすので、手元でも入れて動かす） |
| 見た目 | 主な画面のスクリーンショットを Playwright で撮り、PR で見比べる |

## 9. 未決事項

なし（外から開いた画面のログインは #283 で作る）。
