# Issue 621 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/621
- ブランチ：feat/621-release-integration
- 変更範囲：情報源・役別モデル・教材と配布修正の本番候補。統合元 22 本の固定 SHA は Issue 本文に記録。

## 2026-12-18 17:28 UTC — 本番候補の検証

- 実施内容：origin/main 2142c2e に #618 4cc5ad9、#604 f34a9ad、#605 416c45d、#620 ec05b11 を適用。元のメモと ADR を保持し、日英辞書、保存・実行経路、依存を照合。OpenAPI、Bruno、画面型、設計データを再生成。
- 判断理由：#606・#575 の予行を再現し、制限付きの本はモデル振り分けの前に制限を検査。併用時の章生成・再開と実験本の画面保存を回帰テストに追加した。
- 検証：模擬の Python 関連 163 件と契約 92 サブテスト、Web 312 件とビルド、Ruff・Pyright・依存層・Spectral・ロック検査に成功。通常の uv build で sdist と wheel の画面 228 件が元と一致し、開発依存なしでインポートと CLI 起動を確認。全件検査は GitHub 側で行うため重複実行なし。実推論・実データは使用していない。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/621
- 次の一手：依頼元が GitHub フル CI とレビューを確認して Ready 化とマージを管理。CI 失敗の修正はこの統合ブランチだけで行う。
