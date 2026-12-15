# 0028. 本のサイトは、公開用リポジトリを通して Cloudflare Pages で出す

- 日付：2026-11-23
- 状態：採用（Cloudflare Pages で出すことと、押したときだけ出すことは今も採用。公開用リポジトリに site/ を置く形は [0047](0047-split-delivery-platform.md)（作り直さないリリースを上げる）・[0066](0066-split-reading-room-repository.md)（Reading Room に分ける）・[0106](0106-publish-through-github-api-to-pages.md)（Pages が reading-room を直接組み立てる）で改めた）

## 状況

本のサイト（`books/<本>/site/`）を、インターネットから読めるようにしたかった。

## 決定

- 公開用の非公開 GitHub リポジトリに site/ だけを置き、Cloudflare Pages がそれを見て出す。
- 画面の「テスト公開」は preview ブランチ、「公開」は main ブランチに push する。押したときだけ出し、ループの変更を自動では出さない。
- 検索には載せない（noindex・robots.txt）。トップは Reading Room（本の紹介）。

## 理由

- Cloudflare の鍵を手元に置かずに済む。
- 公開したバージョンの履歴が残り、戻せる。

## ほかの案

- 手元から Cloudflare に直接上げる：鍵を手元に置くことになる（推測：Issue の理由の裏返し）。

## 結果

- 公開の前に、ページと CSS を同じロックの中で組み直すようにした（[#83](https://github.com/hrt-0522/textbook-creator/pull/83)）。
- Content-Security-Policy を入れるかは、まだ決めていない。

## 出典

- [#74](https://github.com/hrt-0522/textbook-creator/issues/74) / [#75](https://github.com/hrt-0522/textbook-creator/pull/75)
- [#78](https://github.com/hrt-0522/textbook-creator/issues/78) / [#79](https://github.com/hrt-0522/textbook-creator/pull/79)
- docs/design.md 12 節、使い方（src/textbook_creator/manual/index.md）9.1 節
