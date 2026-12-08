# 0025. 人に返すのは、人の手が本当に要るものだけにする

- 日付：2026-11-18
- 状態：採用（[0013](0013-decision-ledger.md) の台帳の候補を人に聞く形を変えた）

## 状況

仕上げを人に返さなくしても（[0024](0024-finish-does-not-return-to-human.md)）、台帳の候補、振り分け役の「著者に聞きたいこと」、出典の指摘が、たくさん人に届いていた。原稿を開けば決められるものが多かった。

## 決定

- 用語・呼び方は台帳の決定を正とし、候補は人に聞かずに振り分けで決め切る（A1）。
- 出典が主張を支えていない引用は、正しい資料に差し替えるか外す。出典のない主張は誤りにしない（A2）。
- 修正の振り分け役は著者に聞かず、直す・重複・問題なしだけにする（A3）。
- 修正のページは要確認だけを出し、相談はチャットに渡す（C）。台帳のページで決定の値を差し替えられる（B）。
- 要件書を変えたら影響を見積もり、一部を直すか計画からやり直すかを人が選ぶ（D）。

## 理由

- 人に返すのは、対話しないと直せないものだけ。機械的に片づくものは前の工程で片づける（[#47](https://github.com/hrt-0522/textbook-creator/issues/47)）。
- 正解のない呼び方は、統一されていればよい。
- でたらめな出典より、出典なしのほうがよい。

## ほかの案

- 今までどおり人に聞く：人がいないと進まない。

## 結果

- 「人に聞く」状態で残っていた候補も、次の振り分けで同じ決まりで決め直す。

## 出典

- [#47](https://github.com/hrt-0522/textbook-creator/issues/47)
- [#49](https://github.com/hrt-0522/textbook-creator/pull/49)・[#51](https://github.com/hrt-0522/textbook-creator/pull/51)・[#53](https://github.com/hrt-0522/textbook-creator/pull/53)・[#55](https://github.com/hrt-0522/textbook-creator/pull/55)・[#57](https://github.com/hrt-0522/textbook-creator/pull/57)・[#59](https://github.com/hrt-0522/textbook-creator/pull/59)・[#61](https://github.com/hrt-0522/textbook-creator/pull/61)・[#63](https://github.com/hrt-0522/textbook-creator/pull/63)・[#65](https://github.com/hrt-0522/textbook-creator/pull/65)
- docs/design.md 5・13.1・15 節
