# [#584](https://github.com/hrt-0522/Evertome/issues/584) — Codex

- ブランチ：feat/584-material-selection
- 変更範囲：節の points と計画・執筆・レビューの指示と報告を拡張し、既刊の文字列を維持。 Reading Room UI・公開は対象外。

## 2026-12-18 10:50 UTC — Draft PR 提出前

- 実施内容：節の points と計画・執筆・レビューの指示と報告を拡張し、既刊の文字列を維持。 親 #574
- 判断理由：文章のみと複数教材を扱い、表現の不足を不具合と区別するため。
- 検証：新形式の失敗を確認後、教材・サイト・文書で132件成功、既存文書の file:// 3件は Cloud の Chromium ポリシーで失敗。Ruff、Pyright、lint-imports、Web check/build 成功。
- 残件の Issue：[#574](https://github.com/hrt-0522/Evertome/issues/574)
- 次の一手：担当者が依存順に差分をレビューする。自動マージは設定しない。
