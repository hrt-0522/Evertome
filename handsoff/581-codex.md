# Issue 581 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/581
- ブランチ：feat/581-experiment-form
- 変更範囲：実験の作成画面で各エージェントのモデルを選び、開始前に構成を確認する

## 2026-12-18 11:03 UTC — Draft 準備

- 実施内容・判断理由：依存 #580 https://github.com/hrt-0522/Evertome/pull/599。先行分を除いた差分。Evaluation に実験作成部品を追加。認証済み候補、固定・最新、推論設定を確認して停止状態で作成。#540 の一覧・採点・比較は含めない。
- 検証：Vitest ExperimentForm 2件、tsc・build 成功。実推論・検査精度実験は対象外。初期値はシミュレーション。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/575
- 次の一手：担当者が依存順に差分を確認する。

## 2026-12-18 11:05 UTC — #600 画面の辞書

- 全画面テストの直書き検査で検出された表示文を日英の辞書へ移動。検査は維持。
- ExperimentForm と i18n の 126 件成功。次は #575 の統合検証。

## 2026-12-18 16:41 UTC — リリース準備（#600）

- 担当 Codex、feat/581-experiment-form。依存元 feat/580-experiment-models の文書生成・リリース準備の修正を取り込み、この段階の設計資料を再生成して先行分を差分から外す。
- 検証：生成一致・ADR・モデル・辞書等 128 passed, 1 warning in 23.63s、文書鮮度 OK。
- 次の一手：[親 Issue #575](https://github.com/hrt-0522/Evertome/issues/575) の順にレビュー。Draft のまま維持。
