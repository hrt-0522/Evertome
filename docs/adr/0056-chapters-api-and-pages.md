# 0056. 章を資源にし、章の一覧と章 1 つのページを足す

- 日付：2026-12-12
- 状態：採用（#359）

## 状況

画面の情報設計（[design/ui.md](../design/ui.md) 2・3 節、[0048](0048-two-level-navigation-and-path-urls.md)）で、本の中の案内に「章」を置き、章の一覧と章ごとの詳細（原稿・試行と関門の判定・修正項目・トレース）を出すと決めた。今（2026-12-12）は、次の問題があった。

- 章の様子は、実行のページの「本の状態」タブと成果物のページにしか出ない。どちらも実行 1 つ・成果物の目次の見方で、章を探したり状態で絞ったりできない
- 「この章はなぜ要確認になったか」を見るには、本のフォルダの `write/rounds/<章>/<試行>-<周>/` の JSON を開くしかない（調べ方はプロジェクトの覚え書きにしかない）
- API に章の資源がなく、画面は本の状態（`GET /books/{b}`）の章の要約を読んでいた。章 1,000 では、本の状態に全部を載せられない

## 決定

1. 章を API の資源にする。`GET /books/{book_id}/chapters`（`list_chapters`）は、設計書の並び順で区切って返し、状態（`passed`・`needs_human`・`todo`・`waiting`＝素材待ち）・試行の数・言葉（ID・題・最後の結果）でサーバーが絞り込む。状態ごとの数は絞り込みによらず本の全部を返す。`GET /books/{book_id}/chapters/{chapter_id}`（`get_chapter`）は、章の今の様子・周ごとの判定・この章を直す修正項目を返す。ない章は 404（`chapter_missing`）
2. 周ごとの判定は `write/rounds/` のファイル（執筆役の要約・内容の検査・出典の検査・コードの検証）を読んで、合否・要約・合格を止めた指摘の形にそろえる。判定がまだの周は null
3. 画面は一覧の型の「章」（`/books/{b}/chapters`）と、詳細の型の章 1 つ（`/books/{b}/chapters/{chapter}/{tab}`）。タブは「原稿」「試行と判定」「修正項目」。タブのない URL は原稿へ移す。左の案内では、章 1 つにいるときも「章」を今ここにする
4. 原稿のタブは、成果物の章のページ（`site/chapters/<章>.html`）を枠（iframe）で見せる。枠には `sandbox="allow-scripts allow-popups"` を付け、本のページのスクリプトが画面に触れないようにする（枠の設定は [0123](0123-book-pages-in-screen.md) で上書き）
5. トレースのタブは、トレースを仕事の単位で切ってから（#348・#349）足す。実行の「本の状態」タブは、観測の画面がそろうまで残す（ui.md 11 節）
6. 章の控えは、本の知らせ・実行の知らせ・修正項目の知らせで読み直す（[0050](0050-query-cache-invalidated-by-events.md)。表は `web/src/api/queries.ts`）

## 理由

- 一覧の絞り込みをサーバーで行うと、章 1,000 でも画面が全部を読まずに済む（ui.md 8 節の前提）
- 周の判定を API の型にそろえると、画面がファイルの形（検査役ごとに少しずつ違う）を知らずに済み、Schemathesis が形を確かめられる
- 「なぜ止まったか」を章から引けると、実行をまたいで調べられる。実行のページは実行 1 つしか見えない
- 原稿を画面の中で書き直すのでなく、本のサイトの形で見せれば、読者が読むものと同じものを確かめられる

## ほかの案

- 本の状態（`GET /books/{b}`）に周の判定まで載せる：章 1,000 で重く、知らせのたびに全部を読み直すことになる
- 周の判定をトレース（スパン）から組み立てる：トレースはまだ実行 1 つの単位（#348 の前）で、章をまたいで引けない。判定の正本はファイル
- 原稿を Markdown の下書きのまま画面に出す：組み立て前の HTML は図・出典の番号が入っておらず、読者の見るものと違う

## 結果

- `application/chapters.py`、`entrypoints/api/routers/chapters.py`・`schemas/chapters.py`、テスト `tests/entrypoints/api/test_chapters_api.py`。要件 FR-WR-10（[product/requirements.md](../product/requirements.md)）
- 画面は `web/src/pages/ChaptersPage.tsx`・`ChapterPage.tsx`（と `ChapterPage.test.tsx`）、`routes.tsx`、`lib/router.ts` の `chaptersLink`・`chapterLink`、`api/hooks.ts` の `useChapters`・`useChapter`。画面のテスト `tests/entrypoints/api/test_screen_chapters.py`、狭い画面と axe の検査に章の 2 ページを足した
- チャット欄が今いるページとして「章の一覧」「章 1 つ」を受け取る（`application/chat/context.py`）
- 設計書は [design/ui.md](../design/ui.md) 10・11 節、[design/clients/web.md](../design/clients/web.md)。使い方（manual）に 7.3 節・21.6〜21.7 節を足し、2 節と 21.1 節を直した

## 出典

- AWS Cloudscape「Table view」（絞り込み・ページ送りの一覧から詳細へ） https://cloudscape.design/patterns/resource-management/view/table-view/
- Google AIP-132「Standard methods: List」（区切って返す一覧と絞り込み） https://google.aip.dev/132
- HTML Living Standard「The iframe element」（sandbox 属性） https://html.spec.whatwg.org/multipage/iframe-embed-object.html#attr-iframe-sandbox
