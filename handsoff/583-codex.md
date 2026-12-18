# Issue 583 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/583
- ブランチ：feat/583-model-comparison
- 変更範囲：同じ問題セットで役ごとのモデル構成を比較し、次に試す設定を判断できるようにする

## 2026-12-18 11:07 UTC — Draft 準備

- 実施内容・判断理由：依存 #582 https://github.com/hrt-0522/Evertome/pull/601。先行分を除いた差分。構成と採点条件ごとに分離し、役差分・初周合格・再検査・未修正の再指摘・時間・利用量を追加。互換用の項目と欠損を区別する measurements を併記。
- 検証：比較API・DuckDB 10件、ruff 成功。実推論・検査精度実験は対象外。比較画面は #540 に残す。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/575
- 次の一手：担当者が依存順に差分を確認する。

## 2026-12-18 11:10 UTC — #604 比較に使う候補 API と教材側との照合

- 全体検査で GET /experiment-models の操作一覧への登録漏れを確認。認証の検査対象に追加し、一覧・認証の既存テスト 2 件が成功。
- Cloud の一時コピーで 6285298 に教材側 ef4bd06 の src と tests を適用。実際の WriterReport・Review の material_findings をスタブで保存し、余分な属性を拒否。関連 74 件が成功。
- #575 と #574 の同時編集は docs/adr/README.md の末尾だけがパッチ競合。0109 と 0110〜0112 を番号順で保持し、folders.md の両側の説明と bootstrap.py の両方の注入を維持して設計データを再生成する。
