# Issue 578 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/578
- ブランチ：feat/578-codex-session
- 変更範囲：Codexの認証・利用上限・実行エラーを区別し、同じ構成で再開できるようにする

## 2026-12-18 10:52 UTC — Draft 準備

- 実施内容・判断理由：依存 #577 https://github.com/hrt-0522/Evertome/pull/592。先行分を除いた差分。専用 app-server と排他 proxy に集約し、認証・上限・通信・モデル・実行失敗を分離。既存の待機と再開を使用。
- 検証：pytest -k 'session or limit or resume' 20 passed、ruff。実推論・検査精度実験は対象外。専用サーバー起動とログインは運用者が実施。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/575
- 次の一手：担当者が依存順に差分を確認する。

## 2026-12-18 10:56 UTC — #593 接続検証

- CLI 0.172.0-alpha.2 で proxy --sock を確認。ネット接続を遮断し空の専用領域で試したが、Unix ソケットは所有者・0700 の検査で起動拒否。
- 明示選択の stdio 経由で initialize、account/read（未認証）、model/list 成功。候補の利用権と推論は未検証。#575 では認証後のみ提示する。

## 2026-12-18 16:35 UTC — リリース準備（#593）

- 担当 Codex、feat/578-codex-session。依存元 feat/577-role-models の文書生成・リリース準備の修正を取り込み、先行分を差分から外す。
- 検証：生成一致・ADR・モデル・辞書等 112 passed, 1 warning in 22.99s、文書鮮度 OK。
- 次の一手：[親 Issue #575](https://github.com/hrt-0522/Evertome/issues/575) の順にレビュー。Draft のまま維持。
