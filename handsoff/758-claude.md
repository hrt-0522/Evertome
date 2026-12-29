# Issue 758 — Claude

- Issue：https://github.com/hrt-0522/evertome/issues/758
- ブランチ：`fix/758-trailing-space-edits`
- 変更範囲：`generation/adapters/claude/hooks.py`、テスト、`docs/design/phases/execution.md`

## 2026-12-29 UTC — 末尾の空白が消える書き換えを、書く前に止める

- 実施内容：Edit・MultiEdit で、直す前の文字列の末尾の空白・タブが消えるときは断り、やり直し方を伝える
- 判断理由：指示の文だけでは守れないおそれがある（12 回中 12 回消えていた）。道具の側で空白を足し直す案は、
  わざと消す直しと区別できないので、とらなかった
- 検証：書く前のフックを通すテストで、断ったあと正しい書き換えが通り、周が無効にならないことを確かめた
- 残件の Issue：なし
- 次の一手：Mac に反映し、断られた回数と、やり直しが通ったかを記録で見る
