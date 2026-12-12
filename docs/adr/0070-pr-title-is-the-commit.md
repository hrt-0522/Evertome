# 0070. main のコミットは PR ごとに 1 つ（squash）とし、決まりの中心を PR の題に移す

- 日付：2026-12-12
- 状態：採用（#401）

## 状況

[0023](0023-issue-pr-flow-conventional-commits.md) で「1 つの PR は 1 つのコミット」とし、コミットの題を Conventional Commits にそろえた。ところが実際は次のとおりで、決まりが実際と合っていなかった。

- 自動マージの列は squash でマージし、main のコミットの題は PR の題になる（`scripts/automerge_queue.py`）。PR の中のコミットの数にかかわらず、main には 1 つで入る
- 道具のバージョン（[0042](0042-semver-tags-and-github-releases.md)）も、main のコミット、つまり PR の題の type で決まる
- 開発のセッション（Claude の auto mode）は force push を止めるので、レビューの直しは追いコミットになる。「1 PR 1 コミット」は守れない
- 1 コミットかどうかも、PR の題の形も、何も確かめていなかった

## 決定

1. main のコミットは PR ごとに 1 つ（squash）。PR の中の追いコミットはよい。force push でまとめなくてよい
2. Conventional Commits の形を求めるのは PR の題。CI の「PR の決まり」（`scripts/check_pr_rules.py`）が題を確かめ、合わなければ落とす
3. 2 つの type にまたがる変更は、コミットではなく PR を分ける

## 理由

- 決まりは、仕組みが実際に守らせるところに置く。main の履歴とバージョンを決めるのは PR の題なので、そこを機械で確かめる
- force push をしないと、レビューの経緯が PR に残り、ほかの人の手元の取り出しも壊さない

## ほかの案

- 「1 PR 1 コミット」を CI で確かめる：守るには force push が要り、開発のセッションでは使えない。main の結果は squash と同じ
- 題を確かめない：題が崩れると、バージョンの決め方と変更の記録が崩れる

## 結果

- 題の形が合わない PR は、CI の「PR の決まり」で落ちる。題を直せば動き直す（`edited` で動く）
