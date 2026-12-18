# Issue 609 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/609
- ブランチ：feat/609-mcp-reader
- 変更範囲：許可した MCP 資料を読み取り専用で取得する

## 2026-12-18 16:30 UTC — Draft 準備

- 実施内容と判断理由：外部 MCP を読む JSON クライアントを実装。登録済み検索とリソース読み取りだけに限定し、応答中の別 URI を破棄。模擬 RPC で失効・切断・範囲外を確認。
- 検証：実装前の失敗を確認。pytest tests/test_sources.py・文書（Cloud の file URL 制限の3件を除く）と Ruff 成功。全体検査は #606 に集約。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/606
- 次の一手：feat/610-collection-index との差分をレビュー。実接続・有料推論は対象外。
