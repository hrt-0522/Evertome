# 画面の部品と見た目の決まり

この文書は、画面（`clients/web/`）の部品集と見た目の決まり（デザイントークン）を表す。今を表すので、部品や決まりを変えたら同じ PR で直す。なぜこの形にしたかは [ADR 0051](../adr/0051-design-tokens-and-shadcn-kit.md)、使う道具を選んだ理由は [ADR 0049](../adr/0049-standard-web-foundation-libraries.md)。画面の並びとページの型は [ui.md](ui.md)。

## 1. 層

| 層 | 置き場 | 中身 | 本のことを知るか |
| --- | --- | --- | --- |
| 見た目の決まり | `clients/web/src/styles.css` | 色・角の丸み・文字。意味の名前で 1 か所に | 知らない |
| 基本の部品 | `clients/web/src/components/ui/`（小文字のファイル名） | shadcn/ui（Base UI 版）を手元に持ったもの：ボタン・入力・ダイアログ・タブ・印・カード・お知らせ・表 | 知らない |
| 画面の部品 | `clients/web/src/components/ui/`（大文字のファイル名）、`components/layout/` | 欄（Panel）・状態の印（StatusBadge）・空のとき（EmptyState）など、ページの型を作る部品 | 少し（実行の状態の名前など） |
| 本の部品とページ | `clients/web/src/components/book/` ほか、`clients/web/src/pages/` | 本の見せ方（ループの図・トレース）とページ | 知る |

上の層は下の層だけを使う。ページで色の値（`#0b5a6e` や `cyan-400`）を書かず、意味の名前を使う（#510 で全部置き換えた）。

文字の色は、地との見え方の比（コントラスト）を 4.5 以上にする（WCAG 1.4.3）。控えめな文字は `text-muted-foreground` にし、色の名前（`slate-500` など）は文字にも面にも使わない（`tokens.test.ts` が止める）。まだ使えないものは、薄くする（`opacity`）のではなく点線の枠で表す（薄くすると文字が読みにくくなる）。

## 2. 見た目の決まり（デザイントークン）

名前は shadcn/ui と同じにし、`bg-primary`・`text-muted-foreground`・`border-border` のように使う。地は明るいベージュで、暗い色の組は今は持たない（[ADR 0094](../adr/0094-light-beige-theme-semantic-colors-only.md)）。ページと部品は色を意味の名前でだけ書き、`slate`・`cyan` などの色の名前や `#0a0e16` のような値を直に書かない（`tokens.test.ts` が落とす。例外は影の `shadow-black` と、グラフの系列の値を持つ `lib/palette.ts`）。0051 で足りなかった名前として `function`（関数のノード）・`inset`（へこんだ面）・`input-surface`（入力欄の中）・`sidebar`（左の案内）・`series-1〜4`（グラフの系列）を足した。

| 名前 | 使いどころ |
| --- | --- |
| `background`・`foreground` | 画面の地と、ふつうの文字 |
| `card`・`popover` | 区切った面と、浮いた面（ダイアログ・選択肢） |
| `primary` | いちばんの操作・選んでいるもの。エージェントの色（深い青緑）と同じ |
| `secondary`・`muted`・`accent` | 二番目の操作、控えめな面と文字（`muted-foreground`）、指したときの面 |
| `destructive`・`success`・`warning` | 消す・失敗、終わった・合格、待ち・注意 |
| `border`・`input`・`ring` | 線、入力の枠、キーボードで選んでいる印 |
| `function` | 決まった処理（関数）のノードと、その印（紫） |
| `inset`・`input-surface`・`sidebar` | へこんだ面（コード・ログ）、入力欄の中、左の案内 |
| `series-1`〜`series-4` | グラフの系列（`lib/palette.ts` と同じ値） |
| `radius`（`rounded-sm`〜`rounded-4xl`） | 角の丸み。`--radius` から計算する |

ループの図の色（`agent`・`function`）と書体は、前からの `@theme` にある。

部品が使う色の名前が全部決めてあるかは `clients/web/src/components/ui/tokens.test.ts` が確かめる（決めていない名前は、色が付かないまま黙って抜けるため）。

## 3. 基本の部品

| 部品 | ファイル | 中身（Base UI） | キーボード・読み上げ |
| --- | --- | --- | --- |
| ボタン | `button.tsx` | `Button`。見た目は default・outline・secondary・ghost・destructive・link、大きさは xs〜lg と icon | 止めたら押せない。選ぶと輪が出る |
| 入力 | `input.tsx`・`textarea.tsx` | `Input` | 名札（`label` か `aria-label`）を必ず付ける |
| ダイアログ | `dialog.tsx` | `Dialog`（題・説明・閉じる） | 開くと中に閉じ込め、Escape で閉じる。題と説明が読み上げの名前と説明になる。閉じるボタンの名前は「閉じる」 |
| タブ | `tabs.tsx` | `Tabs` | 矢印のキーで移る。選んだタブの中身だけを出す |
| 印 | `badge.tsx` | 見た目だけ | ― |
| カード | `card.tsx` | 見た目だけ（題・説明・中身・下） | ― |
| お知らせ | `alert.tsx` | `role="alert"` | 出ると読み上げる |
| 引き出し | `sheet.tsx` | `Dialog`（横から出る） | ダイアログと同じ。狭い画面の案内（#370） |
| 表 | `table.tsx` | ふつうの `table` | 列の見出しを `th` にする |

クラスをつなぐ関数 `cn`（`clients/web/src/lib/cn.ts`）は npm の `cn` を出し直したもの（clsx＋tailwind-merge と同じ使い方。[ADR 0077](../adr/0077-cn-package-for-class-merging.md)）。振る舞いは `clients/web/src/lib/cn.test.ts` が押さえる。

shadcn/ui の考え方どおり、部品のコードは手元に持ち、ここで直してよい。取り込みは shadcn の CLI でする（[ADR 0080](../adr/0080-shadcn-parts-via-cli.md)）。設定は `clients/web/components.json`（Base UI 版・style-vega）。この 10 ファイルは CLI の出したままの形で持ち、prettier で整形しない（`.prettierignore`）。直したら、この表とテストも直す。

- 部品を足す：`cd clients/web && npm run ui -- add <部品>`（CLI の版は package.json で固定）。足したら `.prettierignore`・`package.json` の `ui:diff`・`shadcn.test.ts` の一覧にも足す
- 上流との差を見る：`npm run ui:diff`。差が下の「手で直した点」だけなら揃っている。上流の直しを取り込むときは `npm run ui -- add <部品> -o` で上書きし、手で直した点を戻す
- 手で直した点（その行にも「手で直した点」と書く）：閉じるボタンの言葉を今の言語にする（`dialog.tsx`・`sheet.tsx` の `CloseText`、#435）
- 形が外れていないかは `clients/web/src/components/ui/shadcn.test.ts` が確かめる（`cn` を `"cn"` から、ほかの部品を `@/components/ui` から読む、など）

## 4. 一覧の表（DataTable）

一覧の型（[ui.md](ui.md) 3 節）の表は `clients/web/src/components/ui/DataTable.tsx` を使う。TanStack Table の上に、基本の部品の表をかぶせたもの（[ADR 0053](../adr/0053-data-table-on-tanstack-table.md)）。

- 列は `dataColumns<行の型>()` の `accessor`（値のある列。見出しを押すと並べ替え）と `display`（ボタンなど、並べ替えない列）で作る。数の列は `meta: { align: "right" }`
- 並べ替えの向きは、見出しの `aria-sort` で読み上げに伝える。見出しの中のボタンで切り替えるので、キーボードでも並べ替えられる
- `searchLabel` を渡すと探す欄を出し、全部の列の文字から絞り込んで件数を出す。ページに固有の絞り込み（結果・役・章など）は、ページで絞ってから `data` に渡す
- 行を押して開く形にはしない。開くものは、行の中の名前をリンクにする（キーボードと読み上げで使えるように）
- 使っているところ：実行の一覧、参照したリンク、実行のメトリクスの集計（役ごと・道具ごとなど）、トレースの一覧、状態（`pages/StatusPage.tsx`。行の言葉は `lib/statusBoard.ts`）

## 5. 本の概要の部品

- `components/book/LoopDiagram.tsx`：本をつくるループの図（[ADR 0055](../adr/0055-book-overview-hub-loop-diagram.md)）。SVG ではなく番号付きの一覧（`ol`）で描き、フェーズと輪の段を文として読めるようにする。今ここは `aria-current="step"`。状態は色だけでなく文字（「済み」「今ここ」など）でも出す
- `components/book/YourTurnPanel.tsx`：あなたの番。`region`「あなたの番」の中にリンクの一覧
- 何を出すかは `lib/bookOverview.ts`（`overviewPhases`・`currentStep`・`yourTurnItems`）が本の状態から決める。部品は描くだけ。あなたの番の決め方だけはサーバー（`generation/application/status.py`、[ADR 0059](../adr/0059-status-board-and-your-turn-on-the-server.md)）で、`yourTurnItems` は行き先（`yourTurnTarget`）を付ける
- テストは `lib/bookOverview.test.ts`（決め方）と `components/book/BookOverview.test.tsx`（役割・今ここ・リンク・axe）、画面は `tests/entrypoints/api/test_screen_book_overview.py`

### 5.1 トレースの部品

- `components/trace/Waterfall.tsx`：スパンの滝の図。行は一覧（`list`「スパン」）で、スパンの名前はボタン（キーボードで選べる。選んでいる行は `aria-pressed`）。子のあるスパンは左の矢印で開け閉めする。`verdictOf` を渡すと、名前の横に判定（関門・検査役。#349）を出す
- 判定の決め方は `lib/traceVerdicts.ts`（`verdictFor`。関門はその周の合否と指摘の数、検査役はその役の判定）。テストは `lib/traceVerdicts.test.ts`、画面は `tests/entrypoints/api/test_screen_traces.py`（axe を含む）

## 6. テスト

- 主な画面（本の一覧・状態・設定・トレースと、本の中の 12 ページ）は、幅 1440 px と 375 px で axe の違反がなく、375 px で横にはみ出さないことを、Playwright の画面テスト（`tests/entrypoints/api/test_screen_narrow_and_axe.py`）で確かめる。色の見え方（コントラスト）もここで見る
- 一覧の表は `clients/web/src/components/ui/DataTable.test.tsx`（並べ替え・aria-sort・探す欄・空のとき・axe）
- 部品は `clients/web/src/components/ui/kit.test.tsx`（Vitest・Testing Library・jsdom）。役割と名前で見つかること、キーボードで使えること、axe（`clients/web/src/test/axe.ts`）で違反がないことを確かめる。`npm run test`（`npm run check` の中）で動き、CI の画面のジョブで通る
- jsdom では色の見え方（コントラスト）を計れないので、部品のテストでは axe のその規則を外している
- 部品の見本（Storybook）は #372

## 7. まだのこと

- ボタン・入力・印の書き方が、ページごとの Tailwind のクラスのまま残っている。ページを作り直すとき（#358〜#360）に部品へ置き換える。ダイアログ（新しい本・本を消す）は置き換えた（#370）
- 部品の見本（#372）
