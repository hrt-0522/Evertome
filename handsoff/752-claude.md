# Issue 752 — Claude

- Issue：https://github.com/hrt-0522/evertome/issues/752
- ブランチ：`fix/752-restored-chapters`
- 変更範囲：`review_returns.py`、`phases/revise/nodes.py`、テスト、ADR 0129、`docs/design/phases/revision.md`

## 2026-12-29 UTC — 道具が戻した原稿を、人の手直しと取り違えない

- 実施内容：書き直しに失敗して戻したあとと、修正で一部を直したあとに、止まっている章の指紋を取り直す。
  前の道具が残したずれた指紋は、書く前の写しと中身が同じなら、止めたときのままとみなす
- 判断理由：仕上げた本を自動で動かし直さない決まり（ADR 0129）は変えない。Start で動くはずの道が、
  指紋のずれで閉じていたのだけを直した
- 検証：3 つのテストが直す前に落ちるのを確かめた。実際の本の記録では、指紋だけが合わないことを写しで確かめた
- 残件の Issue：なし
- 次の一手：Mac に反映し、Start で 2 章がやり直されるかを見る
