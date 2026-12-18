# Issue 576 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/576
- ブランチ：feat/576-model-choice
- 変更範囲：モデルの指定と実行時に確定したモデルを別の型で表す

## 2026-12-18 10:50 UTC — Draft 準備

- 実施内容・判断理由：#575 の最初の変更。最新の判定は候補の明示情報に限定し、指定と確定結果を分離。ADR 0576 に記録。
- 検証：pytest tests/generation/domain/test_models.py 12 passed、ruff。実推論・検査精度実験は対象外。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/575
- 次の一手：担当者が依存順に差分を確認する。
