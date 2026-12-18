# Issue 580 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/580
- ブランチ：feat/580-experiment-models
- 変更範囲：モデル候補を取得し、実験の作成時に役ごとの設定を保存・取得できるAPIを作る

## 2026-12-18 11:00 UTC — Draft 準備

- 実施内容・判断理由：依存 #579 https://github.com/hrt-0522/Evertome/pull/596。先行分を除いた差分。認証済み候補と役の対応を注入し、全件を検証してから作成。ID に構成の指紋を含め、同じ基準の実験を分離。
- 検証：実験API 7件、OpenAPI・要件・Bruno 20件、Spectral・lint-imports・型生成・tsc 成功。実推論・検査精度実験は対象外。実アカウントの候補は未確認。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/575
- 次の一手：担当者が依存順に差分を確認する。

## 2026-12-18 16:31 UTC — リリース準備（#599）

- 担当 Codex、feat/580-experiment-models。候補 API の登録・認証検査と直接依存 httpx をこの段階で追加し、先行 #596 の修正を反映。
- 検証：修正前に操作一覧と認証の 2 件、配布依存の失敗を再現。修正後はノード・API・配布依存 128 件成功。Ruff、uv lock --check と鮮度確認成功。
- 次の一手：[親 Issue #575](https://github.com/hrt-0522/Evertome/issues/575) の順にレビュー。Draft のまま維持。

## 2026-12-18 16:39 UTC — リリース準備（#599）

- 担当 Codex、feat/580-experiment-models。依存元 feat/579-codex-executor の文書生成・リリース準備の修正を取り込み、この段階の設計資料を再生成して先行分を差分から外す。
- 検証：生成一致・ADR・モデル・辞書等 128 passed, 1 warning in 26.88s、文書鮮度 OK。
- 次の一手：[親 Issue #575](https://github.com/hrt-0522/Evertome/issues/575) の順にレビュー。Draft のまま維持。
