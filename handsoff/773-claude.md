# Issue 773 — Claude

- Issue：https://github.com/hrt-0522/evertome/issues/773
- ブランチ：`fix/773-list-learning-checks`
- 変更範囲：`site/quality.py`、`reports.py`、`docs/design/phases/execution.md`

## 2026-12-31 UTC — 返す教材の一覧を渡す

- 実施内容：`learning_checks` に返す教材の章・id・anchor と件数を指示に並べ、返す形の説明にも書く
- 判断理由：7 件のうち 5 件で返し忘れ、2 回目は必ず全部返した。判断の誤りでなく、指示から読み取れていなかった
- 検証：一覧が指示に載ることをテストで確かめた。実際に減るかは、次の修正の回で数える
- 残件の Issue：なし
- 次の一手：Mac に反映し、やり直しの回数を見る
