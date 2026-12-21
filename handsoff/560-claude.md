# 560 — claude

- Issue：https://github.com/hrt-0522/Evertome/issues/560
- ブランチ：`docs/560-learning-workspace-roadmap`
- 変更範囲：文書だけ（学習ワークスペースのロードマップ、ADR 0114、vision・requirements・layers の「動く教材」の扱い、ロードマップと ADR の一覧）。コードと #574 の試作の PR は対象外

## 2026-12-18 19:30 UTC — 設計と段取りの案を出す

- 実施内容：本人の構想（2026-12-15）と今のリポジトリ（main 2142c2e、試作の #622 のブランチ）を突き合わせ、`docs/product/roadmap/2026-12-18-learning-workspace.md` を書いた。製品のテーマを広げたことを ADR 0114 にした
- 判断理由：12-17 版のロードマップが順番を決めたので、この文書は ② の詳しい設計として置き、正本の順番は変えない。試作は止めず、5 つめのテンプレートの前に約束 6 と `clients/learning-runtime/` へ移すことを推奨した（評価が教材を読めない・期待値の計算が 2 つ・クライアントのテストの置き場がない）
- 検証：`uv run pytest -q tests/docs`（結果は PR に書く）
- 残件の Issue：本人の確認のあとに L-1〜L-8（文書の 12.6 節）を起票する
- 次の一手：本人が 13 節の 2 点を決める。Claude が Issue を作る
