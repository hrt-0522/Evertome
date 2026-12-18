# Issue 610 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/610
- ブランチ：feat/610-collection-index
- 変更範囲：指定資料群を索引化し原文と再照合する

## 2026-12-18 16:29 UTC — Draft 準備

- 実施内容と判断理由：資料群と閲覧者で検索を絞る SQLite 索引を追加。旧版・削除・取消を原文の再検索で検出。章での引用検査は #612。
- 検証：実装前の失敗を確認。pytest tests/test_sources.py・文書（Cloud の file URL 制限の3件を除く）と Ruff 成功。全体検査は #606 に集約。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/606
- 次の一手：feat/608-web-scope との差分をレビュー。実接続・有料推論は対象外。
