# Issue 783 — Claude

- Issue：https://github.com/hrt-0522/evertome/issues/783
- ブランチ：`fix/783-recheck-shared-items`
- 変更範囲：`domain/revisions.py`、`records.py`、`review_returns.py`、`docs/design/phases/revision.md`

## 2026-12-31 UTC — 章をまたぐ項目を、章が直ったら確かめ直す

- 実施内容：章を設計・組立に戻した項目に「章が直るのを待つ」メモを付け、待つ章が直ったら採用に戻す。1 回だけ
- 判断理由：もう直っているかを道具だけでは決められない。採用に戻せば、直す役と検査役がいつもの手順で確かめる
- 検証：作り物の本で、待つ → 章が合格 → 採用に戻る → 同じ理由で落ちたら戻さない、の順を確かめた
- 残件の Issue：なし
- 次の一手：Mac に反映する。いま残っている 1 件は、画面と同じ API で採用し直す
