# 0042. 道具のバージョンはコミットの type から自動で決めてタグにし、変更の記録は GitHub の Release にする

- 日付：2026-12-10
- 状態：採用

## 状況

道具は「main に入ったコミットがそのままリリース」の形で育ててきた。`pyproject.toml` の version は 0.1.0 のまま一度も上げておらず、タグも GitHub の Release もない。コミットの ID だけでは、2 つのバージョンのどちらが新しいか、その間に互換を壊す変更があったかが分からない。観測の設計（[0037](0037-otlp-and-contracts-first.md)）では、記録に道具のバージョン（`service.version`）を付ける。

コミットはすでに Conventional Commits にそろっていて（[0023](0023-issue-pr-flow-conventional-commits.md)）、CI が PR の形を確かめ、CI が通れば自動でマージする（[0027](0027-automerge-with-actions.md)）。

## 決定

- 道具のバージョンは Semantic Versioning 2.0.0 にする。前のタグからのコミットの type で上げ方を機械で決める（`!` は大きい番号、`feat` は真ん中、`fix`・`perf` は小さい番号。それ以外だけならリリースしない）。
- API の v1 を固めるまでは 0.y.z のまま。v1 を固めたら 1.0.0 にする。
- main にマージされ、上げるべきコミットが入ったら、CI がタグと GitHub の Release を作る。人がマージするリリースの PR は作らない。
- 番号の正本は git のタグ。`pyproject.toml` には書き込まず、ビルドのときにタグから読む。
- 変更の記録の正本は GitHub の Release（コミットの要約を type ごとに並べたもの）。CHANGELOG.md は置かない。

## 理由

- 番号を type から機械で決めれば、上げ忘れや上げ違いを人の注意に頼らずに防げる。コミットの形は CI がもう確かめている。
- 人がマージするリリースの PR は、本人を止める（human on the loop。[0001](0001-human-on-the-loop.md)）。
- `pyproject.toml` や CHANGELOG.md を CI が書き換えると main へのコミットが要り、自動マージの流れ（main に遅れた PR を追いつかせて CI をやり直す）とぶつかる。タグと Release は main を書き換えない。

## ほかの案

- **番号を付けない（コミットの ID のまま）**：新旧と互換を壊す変更が分からない。
- **日付のバージョン（CalVer）**：いつ出たかは分かるが、互換を壊すかが番号から分からない。API の大きなバージョンとそろえられない。
- **release-please などのリリースの PR**：CHANGELOG.md を持てるが、人がマージする PR が増え、main への書き込みが要る。

## 結果

- 道具のバージョンの決まりは [development/releases.md](../development/releases.md) に書く。
- 番号をタグから読む仕組みと、タグと Release を作る CI は、別の Issue で作る。

## 出典

- [Semantic Versioning 2.0.0](https://semver.org/lang/ja/)、[Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/)
- 2026-12-10 本人の了承（プロジェクトのチャット）
- [#197](https://github.com/hrt-0522/textbook-creator/issues/197)
