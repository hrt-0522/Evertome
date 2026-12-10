# 0027. CI が通った PR は、GitHub Actions で自動でマージする

- 日付：2026-11-22
- 状態：採用

## 状況

Claude の作業環境は PR のマージを「人の承認が要る操作」として止めるので、CI が通っても毎回本人の承認を待っていた。GitHub の自動マージは、非公開のリポジトリでは無料のプランで使えない（branch protection が「Upgrade to GitHub Pro」で断られる）。

## 決定

- `automerge` のラベルが付いた PR を、CI が成功で終わったとき（`workflow_run`）に Actions が squash でマージする。
- マージの前に、PR が開いている・ラベルがある・CI が確かめた commit が今の先頭と同じ・main より遅れていない、を確かめる。
- 文書だけの PR でも CI を通す。

## 理由

- マージを決めるのは人の承認ではなく CI の結果にする。
- ラベルを外せば止められる。

## ほかの案

- GitHub Pro に上げて標準の自動マージを使う：費用がかかる。
- 毎回人がマージする：待ちが増える。

## 結果

- 12-08 に、自動マージした PR の `Closes` で Issue が閉じなかったので、issues の書き込み権限を足した（[#106](https://github.com/hrt-0522/textbook-creator/pull/106)）。
- 12-10 に、並べて出した PR が取り込みと CI をやり直し続けて Actions の無料の分を使い切ったので、1 本ずつ順番に進める形に変えた（[0041](0041-serial-automerge-queue.md)）。
- 本人の希望「確認が済んだ変更は、いちいち聞かずに PR からマージまで進める」は、この仕組みの上で成り立っている。

## 出典

- [#76](https://github.com/hrt-0522/textbook-creator/issues/76) / [#77](https://github.com/hrt-0522/textbook-creator/pull/77)
- [#105](https://github.com/hrt-0522/textbook-creator/issues/105) / [#106](https://github.com/hrt-0522/textbook-creator/pull/106)
- docs/contributing.md 0 節
