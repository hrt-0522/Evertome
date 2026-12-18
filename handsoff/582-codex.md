# Issue 582 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/582
- ブランチ：feat/582-model-records
- 変更範囲：実行記録に役ごとの指定モデルと実際に使ったモデル・版・推論設定を残す

## 2026-12-18 11:05 UTC — Draft 準備

- 実施内容・判断理由：依存 #581 https://github.com/hrt-0522/Evertome/pull/600。先行分を除いた差分。設定の指紋に指定と確定結果を追加。既存スパンに呼び出しと応答 ID・取得できた利用量を残す。採点条件は既存の evaluator_version を再利用。
- 検証：pytest test_config_version.py と codex 15件成功。実推論・検査精度実験は対象外。実行時に提供元が返さない版・推論強度は不明。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/575
- 次の一手：担当者が依存順に差分を確認する。
