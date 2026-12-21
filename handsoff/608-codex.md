# Issue 608 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/608
- ブランチ：feat/608-web-scope
- 変更範囲：Web の取得先を転送ごとに検証する

## 2026-12-18 16:28 UTC — Draft 準備

- 実施内容と判断理由：外部の検索サービスに語を送らず指定ページ内を検索。URL と各転送先を検証し、許可範囲を越えたら停止。
- 検証：実装前の失敗を確認。pytest tests/test_sources.py・文書（Cloud の file URL 制限の3件を除く）と Ruff 成功。全体検査は #606 に集約。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/606
- 次の一手：feat/607-source-policy との差分をレビュー。実接続・有料推論は対象外。
