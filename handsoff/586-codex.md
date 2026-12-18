# [#586](https://github.com/hrt-0522/Evertome/issues/586) — Codex

- ブランチ：feat/586-code-editor
- 変更範囲：python-int-v1 の範囲を明示し、専用 Worker と期待値の検査、他言語と JS 無効時の静的表示を追加。 Reading Room UI・公開は対象外。

## 2026-12-18 10:56 UTC — Draft PR 提出前

- 実施内容：python-int-v1 の範囲を明示し、専用 Worker と期待値の検査、他言語と JS 無効時の静的表示を追加。 親 #574。依存 #585（PR #594）。先行ブランチ feat/585-svg-diagram からの差分のみ。
- 判断理由：読者の入力に通信・認証・DOM 操作を許さず、実際の Python の一部で学ぶため。
- 検証：先行テスト2件の失敗後、編集・再実行・停止・時間/出力上限・不正入力・期待値の検査成功。Reading Room の public/_headers を再現。既定ホストへの HEAD は Cloud プロキシ 403。
- 残件の Issue：[#574](https://github.com/hrt-0522/Evertome/issues/574)
- 次の一手：担当者が依存順に差分をレビューする。自動マージは設定しない。
