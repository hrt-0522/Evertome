# Issue 583 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/583
- ブランチ：feat/583-model-comparison
- 変更範囲：同じ問題セットで役ごとのモデル構成を比較し、次に試す設定を判断できるようにする

## 2026-12-18 11:07 UTC — Draft 準備

- 実施内容・判断理由：依存 #582 https://github.com/hrt-0522/Evertome/pull/601。先行分を除いた差分。構成と採点条件ごとに分離し、役差分・初周合格・再検査・未修正の再指摘・時間・利用量を追加。互換用の項目と欠損を区別する measurements を併記。
- 検証：比較API・DuckDB 10件、ruff 成功。実推論・検査精度実験は対象外。比較画面は #540 に残す。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/575
- 次の一手：担当者が依存順に差分を確認する。
