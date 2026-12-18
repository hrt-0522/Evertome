# Issue 579 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/579
- ブランチ：feat/579-codex-executor
- 変更範囲：Codexの実行器を役ごとに選べるようにし、実験用の本で執筆を試す

## 2026-12-18 10:57 UTC — Draft 準備

- 実施内容・判断理由：依存 #578 https://github.com/hrt-0522/Evertome/pull/593。先行分を除いた差分。役別に実行器を選択。Codex の書込権限を与えず検証済みの原稿と参考文献だけ保存。修正の内容検査も共通化。
- 検証：pytest tests/generation/adapters/{claude,codex} 40 passed。実推論・検査精度実験は対象外。複数ページの fixer、図・コードの書き出しは対象外。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/575
- 次の一手：担当者が依存順に差分を確認する。

## 2026-12-18 16:28 UTC — リリース準備（#596）

- 担当 Codex、feat/579-codex-executor。#604 の日英メモ修正をこの段階で適用。間接依存に頼らず jsonschema を配布依存に明記。
- 検証：直書きと依存の失敗を再現後、ノードメモ・Codex・配布依存・ADR 111 件成功。Ruff、lint-imports、uv lock --check 成功。
- 次の一手：[親 Issue #575](https://github.com/hrt-0522/Evertome/issues/575) の順にレビュー。Draft のまま維持。

## 2026-12-18 16:30 UTC — リリース準備（#596）

- 担当 Codex、feat/579-codex-executor。辞書の追加を設計文書にも反映。codex_role と codex_output の原因と表示方法を記載。
- 検証：鮮度検査の失敗をローカルでも再現。設計追記後に PR 差分で scripts/check_docs_freshness.py の problems が空。
- 次の一手：[親 Issue #575](https://github.com/hrt-0522/Evertome/issues/575) の順にレビュー。Draft のまま維持。

## 2026-12-18 16:36 UTC — リリース準備（#596）

- 担当 Codex、feat/579-codex-executor。依存元 feat/578-codex-session の文書生成・リリース準備の修正を取り込み、先行分を差分から外す。
- 検証：生成一致・ADR・モデル・辞書等 125 passed, 1 warning in 20.59s、文書鮮度 OK。
- 次の一手：[親 Issue #575](https://github.com/hrt-0522/Evertome/issues/575) の順にレビュー。Draft のまま維持。
