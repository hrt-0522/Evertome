# Issue 577 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/577
- ブランチ：feat/577-role-models
- 変更範囲：実験用の本でエージェントごとにモデルを指定し、未指定の役は従来の設定を使う

## 2026-12-18 10:50 UTC — Draft 準備

- 実施内容・判断理由：依存 #576 https://github.com/hrt-0522/Evertome/pull/590。先行分を除いた差分。実験本のみ役の対応を確認し、既定値を含む構成を固定。再読込時の再解決を防止。
- 検証：pytest tests/generation/domain/test_models.py 13 passed。実推論・検査精度実験は対象外。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/575
- 次の一手：担当者が依存順に差分を確認する。

## 2026-12-18 16:35 UTC — リリース準備（#592）

- 担当 Codex、feat/577-role-models。#592 単体で生成一致検査が失敗したため、役別設定のクラス情報を再生成。
- 検証：生成一致・ADR・モデル・辞書等 112 passed, 1 warning in 15.08s、文書鮮度 OK。
- 次の一手：[親 Issue #575](https://github.com/hrt-0522/Evertome/issues/575) の順にレビュー。Draft のまま維持。
