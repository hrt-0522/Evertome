# 0053. 一覧の表は TanStack Table の上に 1 つの部品（DataTable）として作り、行は押させず名前をリンクにする

- 日付：2026-12-12
- 状態：採用（#371）

## 状況

[0049](0049-standard-web-foundation-libraries.md) で、表は TanStack Table にすると決めた。今の一覧の表（実行の一覧・参照したリンク・メトリクスの集計）は、ページごとに `table` を手で書いていて、次の問題があった（2026-12-12 に確かめた）。

- 並べ替えができない。並びは API かページの決め打ち
- 実行の一覧は行全体を押して開く形で、行がリンクでもボタンでもない。キーボードで開けず、読み上げでも開けると分からない
- 見出し・余白・数の寄せ方がページごとに違う

入れた TanStack Table は 9 版で、8 版から使い方が変わっている（使う機能を `tableFeatures` で選ぶ）。

## 決定

1. 一覧の表は `web/src/components/ui/DataTable.tsx` の 1 つの部品にする。中身は TanStack Table（並べ替え・全部の列からの絞り込み）、見た目は基本の部品の表（[0051](0051-design-tokens-and-shadcn-kit.md)）
2. 並べ替えは列の見出しの中のボタンで切り替え、向きを `aria-sort` で伝える。値のない列（ボタンなど）は並べ替えない
3. 行を押して開く形はやめ、行の中の名前をリンクにする
4. ページ固有の絞り込み（結果・役・章など）はページで絞ってから渡す。部品が持つのは全部の列から探す欄だけ
5. 使う TanStack Table の機能は、並べ替え・列の絞り込み・全体の絞り込みだけにする（行の選択・ページ送り・列の幅などは、要るときに足す）

## 理由

- 1 つの部品にすると、並べ替え・読み上げ・見た目を 1 か所で直せる。ページは列を決めるだけになる
- 見出しのボタンと `aria-sort` は、WAI-ARIA の並べ替えのできる表の作り方どおり
- 行を押す形は、キーボードと読み上げで使えない（WCAG 2.1.1）。名前をリンクにすれば、ほかの列の文字を選んでコピーもできる
- ページ固有の絞り込みは、選ぶものがページごとに違う。部品に入れると部品が本のことを知ることになる
- 9 版は使う機能を選ぶ形なので、使わない機能のコードが入らない

## ほかの案

- ページごとに TanStack Table を直接使う：並べ替えのボタンや `aria-sort` をページごとに書くことになる
- 8 版を使う：これから 9 版に移ることになる。9 版が今の版
- 行を押す形のまま `tabindex` と Enter を足す：行がリンクの役を持つことになり、読み上げで役が伝わらない

## 結果

- `DataTable.tsx` と `DataTable.test.tsx`（並べ替え・aria-sort・探す欄・空のとき・axe）
- 実行の一覧（`RunsPage.tsx`）、参照したリンク（`LinksPage.tsx`）、メトリクスの集計（`BucketTable.tsx`）を置き換えた
- 設計書は [design/components.md](../design/components.md) 4 節。使い方（manual）の実行の一覧の説明を直した

## 出典

- TanStack Table https://tanstack.com/table/latest
- WAI-ARIA Authoring Practices「Sortable Table」 https://www.w3.org/WAI/ARIA/apg/patterns/table/examples/sortable-table/
- WCAG 2.2「2.1.1 Keyboard」 https://www.w3.org/TR/WCAG22/
