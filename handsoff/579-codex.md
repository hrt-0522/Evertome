# Issue 579 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/579
- ブランチ：feat/579-codex-executor
- 変更範囲：Codexの実行器を役ごとに選べるようにし、実験用の本で執筆を試す

## 2026-12-18 10:57 UTC — Draft 準備

- 実施内容・判断理由：依存 #578 https://github.com/hrt-0522/Evertome/pull/593。先行分を除いた差分。役別に実行器を選択。Codex の書込権限を与えず検証済みの原稿と参考文献だけ保存。修正の内容検査も共通化。
- 検証：pytest tests/generation/adapters/{claude,codex} 40 passed。実推論・検査精度実験は対象外。複数ページの fixer、図・コードの書き出しは対象外。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/575
- 次の一手：担当者が依存順に差分を確認する。
