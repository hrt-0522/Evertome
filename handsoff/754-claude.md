# Issue 754 — Claude

- Issue：https://github.com/hrt-0522/evertome/issues/754
- ブランチ：`fix/754-same-second-plans`
- 変更範囲：`tests/generation/application/test_review_returns.py` だけ

## 2026-12-29 UTC — 計画の並びに頼らないテストにする

- 実施内容：最後の計画と番号が違う計画を選んで、別の実行の証跡では通らないことを確かめる
- 判断理由：実行の番号は秒までなので、同じ秒の 2 つは並びが乱数で決まる。確かめる中身は変えない
- 検証：CI の記録で、2 つの計画が同じ秒に動いていたのを確かめた。並びを逆にしても通る
- 残件の Issue：なし
- 次の一手：main に入ったら PR 741 に取り込む
