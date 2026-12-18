# Issue 582 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/582
- ブランチ：feat/582-model-records
- 変更範囲：実行記録に役ごとの指定モデルと実際に使ったモデル・版・推論設定を残す

## 2026-12-18 11:05 UTC — Draft 準備

- 実施内容・判断理由：依存 #581 https://github.com/hrt-0522/Evertome/pull/600。先行分を除いた差分。設定の指紋に指定と確定結果を追加。既存スパンに呼び出しと応答 ID・取得できた利用量を残す。採点条件は既存の evaluator_version を再利用。
- 検証：pytest test_config_version.py と codex 15件成功。実推論・検査精度実験は対象外。実行時に提供元が返さない版・推論強度は不明。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/575
- 次の一手：担当者が依存順に差分を確認する。

## 2026-12-18 16:41 UTC — リリース準備（#601）

- 担当 Codex、feat/582-model-records。依存元 feat/581-experiment-form の文書生成・リリース準備の修正を取り込み、この段階の設計資料を再生成して先行分を差分から外す。
- 検証：生成一致・ADR・モデル・辞書等 129 passed, 1 warning in 15.42s、文書鮮度 OK。
- 次の一手：[親 Issue #575](https://github.com/hrt-0522/Evertome/issues/575) の順にレビュー。Draft のまま維持。
