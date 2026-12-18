# Issue 607 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/607
- ブランチ：feat/607-source-policy
- 変更範囲：取得元と証拠の判定を共通化する

## 2026-12-18 16:27 UTC — Draft 準備

- 実施内容と判断理由：ADR 0113。台帳と添付の役割を保ち、開始時の上限と現時点の許可を取得前後で照合。実行器からの呼び出しは #612。
- 検証：実装前の失敗を確認。pytest tests/test_sources.py・文書（Cloud の file URL 制限の3件を除く）と Ruff 成功。全体検査は #606 に集約。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/606
- 次の一手：main との差分をレビュー。実接続・有料推論は対象外。
