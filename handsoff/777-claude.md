# Issue 777 — Claude

- Issue：https://github.com/hrt-0522/evertome/issues/777
- ブランチ：`fix/777-code-named-in-conditions`
- 変更範囲：`chapter_code.py`、`docs/design/phases/execution.md`

## 2026-12-31 UTC — 設計は掲載コードの欄だけを数える

- 実施内容：設計の文章に出てくる名前は数えず、掲載コードのファイル名だけを見る。消すときも一覧と同じ判定にした
- 判断理由：実際の本の合格の条件に「古い名前が残っていない」とあり、その文で「使っている」と数えていた
- 検証：実際の本で掲載コードの欄だけを数えると、古い 4 本だけが挙がった（読むだけの確認）。テストの設計にも同じ文を入れた
- 残件の Issue：なし
- 次の一手：Mac に反映し、5・6 章をやり直す
