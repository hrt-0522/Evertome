# 0023. 直すときは Issue → ブランチ → PR、コミットは Conventional Commits

- 日付：2026-11-12
- 状態：採用（マージのしかたは [0027](0027-automerge-with-actions.md) で自動にした）

## 状況

11-10 から PR で直すようになった（[#2](https://github.com/hrt-0522/textbook-creator/pull/2)）が、コミットのメッセージの書き方も、Issue を作るかどうかもまちまちだった。

## 決定

- コミットのメッセージは Conventional Commits（`feat:`・`fix:`・`docs:` など）にそろえる（11-12、[#10](https://github.com/hrt-0522/textbook-creator/pull/10)）。
- 直すときは、Issue に書く → Issue ごとにブランチ（`<type>/<Issue番号>-<英語>`）→ テスト → 1 つの PR に 1 つのコミット → `Closes #番号`（11-15、[#28](https://github.com/hrt-0522/textbook-creator/pull/28)）。
- 大きな粒の予定は docs/todo.md、細かい経過は Issue に書く。

## 理由

- 何を・なぜ直したかを Issue に残せば、あとで追える。
- 書き方をそろえれば、履歴から変更の種類が分かる。

## ほかの案

- main に直接コミット：速いが、理由が残らない。

## 結果

- 2026-12-05 に、Issue を作らずに PR を出したことを本人が指摘し、改めて「1 件ずつ Issue を作ってから PR」と決めた。
- この ADR と history.md も、この流れで書いている（#111）。

## 出典

- [#10](https://github.com/hrt-0522/textbook-creator/pull/10)
- [#27](https://github.com/hrt-0522/textbook-creator/issues/27) / [#28](https://github.com/hrt-0522/textbook-creator/pull/28)
- docs/contributing.md 0〜3 節
- 2026-12-05 の本人の指摘（プロジェクトの記憶）

- 2026-12-12：「1 つの PR は 1 つのコミット」を、main に squash で 1 つ入る形に改め、題の形は PR の題で確かめることにした（[0068](0068-pr-title-is-the-commit.md)）。
