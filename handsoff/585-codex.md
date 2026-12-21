# [#585](https://github.com/hrt-0522/Evertome/issues/585) — Codex

- ブランチ：feat/585-svg-diagram
- 変更範囲：flow-v1 の平文を折り返し、説明付き SVG を章の印に展開。再構築時も不正な図を拒否。 Reading Room UI・公開は対象外。

## 2026-12-18 10:52 UTC — Draft PR 提出前

- 実施内容：flow-v1 の平文を折り返し、説明付き SVG を章の印に展開。再構築時も不正な図を拒否。 親 #574。依存 #584（PR #591）。先行ブランチ feat/584-material-selection からの差分のみ。
- 判断理由：既刊の HTML → PNG 経路を維持し、新しい図を静的に拡大表示するため。
- 検証：失敗5件を先に確認。サイト・教材17件成功。Chromium 360/1200px、再構築、模擬 PNG と SVG の tar 作成・展開、Ruff 成功。
- 残件の Issue：[#574](https://github.com/hrt-0522/Evertome/issues/574)
- 次の一手：担当者が依存順に差分をレビューする。自動マージは設定しない。

## 2026-12-18 10:55 UTC — #594

- Reading Room の style-src に合わせて同梱 CSS に移行。公開設定のヘッダーを再現した Chromium を含む試作章6件成功。実ホストへの HEAD は Cloud のプロキシが 403。
- [#574](https://github.com/hrt-0522/Evertome/issues/574) の後続も同じヘッダーで確認する。
