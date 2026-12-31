# Issue 769 — Claude

- Issue：https://github.com/hrt-0522/evertome/issues/769
- ブランチ：`fix/769-unseen-finish-findings`
- 変更範囲：`phases/finish/nodes.py`、API の仕上げの型、テスト、`docs/design/phases/finishing.md`

## 2026-12-31 UTC — 見ないまま終わった指摘を、修正に回す

- 実施内容：飛ばした束の指摘と、報告になかった指摘に印を付け、修正の候補に回す
- 判断理由：仕上げは 1 回で終わるので、ここで落とすと次の仕上げまで誤りが残る。仕上げエージェントが判断して
  直さなかったものは、振り分け役にもう一度考えさせても同じなので回さない
- 検証：セッションが落ちる場合と、報告に抜けがある場合のテストが、直す前に落ちるのを確かめた
- 残件の Issue：なし
- 次の一手：Mac に反映し、次の仕上げで候補の数を見る
