# [#589](https://github.com/hrt-0522/Evertome/issues/589) — Codex

- ブランチ：feat/589-template-feedback
- 変更範囲：最新の計画と各検査の記録から本・章単位で不足を集計し、改善提案と前回対象の再検査結果をローカル JSON で比較。 Reading Room UI・公開は対象外。

## 2026-12-18 11:05 UTC — Draft PR 提出前

- 実施内容：最新の計画と各検査の記録から本・章単位で不足を集計し、改善提案と前回対象の再検査結果をローカル JSON で比較。 親 #574。依存 #588（PR #598）。先行ブランチ feat/588-captioned-video からの差分のみ。
- 判断理由：再試行や設定ミスを共通テンプレートの不足として重複計上せず、生成済みの本を変更せずに検証するため。
- 検証：先行失敗後、2冊の再試行・誤った期待値・改訂後の比較に成功。教材・サイト・文書148件成功（file:// 制約の既存3件を除外）。4種類の試作章を実 CSS で再構築して tar 展開、360/1280px・コード・更新位置・4秒動画を確認。Ruff、Pyright、lint-imports 成功。
- 残件の Issue：[#574](https://github.com/hrt-0522/Evertome/issues/574)
- 次の一手：担当者が依存順に差分をレビューする。自動マージは設定しない。

## 2026-12-18 16:39 UTC — リリース準備（#602）

- 担当 Codex、feat/589-template-feedback。#605 の負荷時に停止前に次のコマに進む失敗を再現。#597 起点で停止中の1500msと再開後の750msごとの値を確認。本体に変更なし。
- 検証：Chromium 1 passed, 15 deselected in 19.82s、Ruff、文書鮮度 OK。
- 次の一手：[親 Issue #574](https://github.com/hrt-0522/Evertome/issues/574) の順にレビュー。Draft のまま維持。
