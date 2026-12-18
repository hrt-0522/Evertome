# [#587](https://github.com/hrt-0522/Evertome/issues/587) — Codex

- ブランチ：feat/587-gradient-animation
- 変更範囲：gradient-v1 の座標・数表・期待値検査、再生・停止・一歩・初期化を追加。 Reading Room UI・公開は対象外。

## 2026-12-18 10:58 UTC — Draft PR 提出前

- 実施内容：gradient-v1 の座標・数表・期待値検査、再生・停止・一歩・初期化を追加。 親 #574。依存 #586（PR #595）。先行ブランチ feat/586-code-editor からの差分のみ。
- 判断理由：学習率と損失の関係を操作して確認し、動きを抑える設定や JS 無効時にも読めるようにするため。
- 検証：先行2件失敗後、サイト・教材22件成功。配信 CSP 下の Chromium でキー、数値、座標、静的代替を確認。
- 残件の Issue：[#574](https://github.com/hrt-0522/Evertome/issues/574)
- 次の一手：担当者が依存順に差分をレビューする。自動マージは設定しない。

## 2026-12-18 16:37 UTC — リリース準備（#597）

- 担当 Codex、feat/587-gradient-animation。#605 の負荷時に停止前に次のコマに進む失敗を再現。#597 起点で停止中の1500msと再開後の750msごとの値を確認。本体に変更なし。
- 検証：Chromium 1 passed, 10 deselected in 23.21s、Ruff、文書鮮度 OK。
- 次の一手：[親 Issue #574](https://github.com/hrt-0522/Evertome/issues/574) の順にレビュー。Draft のまま維持。
