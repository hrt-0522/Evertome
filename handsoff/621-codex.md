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

## 2026-12-21 04:11 UTC — PR #622 に main の #623 を取り込む

- 実施内容：feat/621-release-integration の 9722443 に origin/main a4d78cb をマージ。競合した docs/adr/README.md に 0109〜0113 と 0114 を番号順で残した。
- 判断理由：試作と情報源の決定、学習ワークスペースの方針は両立する。ADR 本文・状態を変えず、要件書を含めて両側の追加・削除行がこのメモの追記前にそれぞれ元の差分と一致することを確認した。
- 検証：設計資料の build_docs_data.py --check と文書の鮮度規則、git diff --check に成功。再生成不要。文書と OpenAPI は通常の Chromium で 132 件成功、3 件は Cloud が file:// を拒否。docs/site/ の参照だけを一時的にループバック HTTP に替え、同じ検査で 135 件成功（非推奨警告 1 件）。テスト・CI の変更、推論・実データの使用なし。
- 残件の Issue：https://github.com/hrt-0522/Evertome/issues/621
- 次の一手：依頼元のプロジェクトチャットで PR #622 の Ready 化・フル CI 起動と成功確認・マージを管理する。
