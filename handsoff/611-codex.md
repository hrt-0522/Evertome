# Issue 611 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/611
- ブランチ：feat/611-source-settings
- 変更範囲：本の情報源を画面と API で設定する

## 2026-12-18 16:34 UTC — Draft 準備

- 実施内容と判断理由：作成時と停止中の設定を同じ登録・権限検査に通す。未設定は保持、空なら取得なし。単一閲覧主体の構成。実行制御 #612 と併せてレビューし、単独で運用しないこと。
- 検証：API・画面の失敗を先に確認。設定・画面・Bruno 16件、画面309件、ビルド、Spectral、Pyright、lint-imports、Ruff、情報源と文書126件成功（file URL の3件は別検査）。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/606
- 次の一手：feat/609-mcp-reader との差分をレビュー。実接続・有料推論は対象外。
