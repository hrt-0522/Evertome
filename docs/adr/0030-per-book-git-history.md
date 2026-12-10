# 0030. 本ごとに git でバージョンを記録し、非公開リポジトリに控えを送る

- 日付：2026-11-27
- 状態：採用（それまでの「books/ は git に入れない」を変えた）

## 状況

本（books/<本>/）は git に入っておらず、修正の履歴をたどれず、前のバージョンに戻せず、Mac の中にしかなかった。

## 決定

- 本ごとに git のリポジトリを作り（books/<本>/.git）、区切り（要件書・設計書の確定、章の結果、仕上げ、修正項目の結果、公開など）のたびに道具が自動でコミットする。
- 本ごとの非公開 GitHub リポジトリに push して控えにする。
- 書き出し（site/）や生ログは入れない。記録や控えの失敗でループは止めない。

## 理由

- 本は直し続けるものなので、いつ何で変わったかを 1 か所でたどれる必要がある。
- 道具のリポジトリに本を入れると、道具の履歴と本の履歴が混ざる（推測）。

## ほかの案

- 控えを Google Drive に置く：12-07 に本人と見送った。git の履歴は Drive の同期で壊れやすい。

## 結果

- 12-06 に、本を作ったら控えのリポジトリ（book-<公開用の名前>）を Mac の gh で自動で作るようにした（[#102](https://github.com/hrt-0522/textbook-creator/pull/102)）。
- 本の一覧に控えと公開の状態を出す件は未着手（[#101](https://github.com/hrt-0522/textbook-creator/issues/101)）。

## 出典

- [#86](https://github.com/hrt-0522/textbook-creator/issues/86) / [#88](https://github.com/hrt-0522/textbook-creator/pull/88)
- [#100](https://github.com/hrt-0522/textbook-creator/issues/100) / [#102](https://github.com/hrt-0522/textbook-creator/pull/102)
- docs/design.md 12 節
