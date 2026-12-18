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
