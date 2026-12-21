# Issue 624 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/624
- ブランチ：`fix/624-official-provider-sdks`
- 変更範囲：両提供元の接続・モデル一覧、専用認証、依存、テストと運用・設計文書。実アカウント、実推論、Mac の設定と旧 PR は対象外。

## 2026-12-21 12:29 UTC — Draft PR の準備

- 実施内容：main e957cf2 から開始。Codex の独自通信を openai-codex 0.179.0 に移行し、Claude の一覧は anthropic 2.23.0 の models.list に移した。生成は Claude Agent SDK を維持。ADR 0115 と旧常駐サーバーからの移行手順を追加し、設計資料を再生成した。
- 判断理由：空の専用領域でも一覧が返るので、ChatGPT 認証を先に確かめる。SDK の起動・終了中も排他を保ち、旧 server.sock が残る間は開始しない。役の指定や親環境の鍵でアプリの専用認証を上書きしない。
- 検証：関連・OpenAPI 124 件、文書 124 件成功。Cloud の設計資料の描画検査は一時的なローカル HTTP で実行。Ruff、Pyright、層の規則、依存ライセンス、lock、生成物、開発依存なしの import を確認。空の専用領域で実 SDK の認証確認・一覧・読み取り専用スレッドと終了まで確認し、ターンは模擬通知で検証した。Claude の一覧は SDK に模擬応答を渡して確認した。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/624
- 次の一手：依頼元が Draft PR をレビューし、フル CI を確認する。導入時は専用常駐サーバーを停止し、専用ログインでの候補取得を確認する。
