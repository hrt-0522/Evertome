# [#588](https://github.com/hrt-0522/Evertome/issues/588) — Codex

- ブランチ：feat/588-captioned-video
- 変更範囲：動画のある本に限り FFmpeg で更新列から WebM を生成、WebVTT と書き起こしを同梱。既存素材は形式・サイズ・パスを検査。 Reading Room UI・公開は対象外。

## 2026-12-18 11:00 UTC — Draft PR 提出前

- 実施内容：動画のある本に限り FFmpeg で更新列から WebM を生成、WebVTT と書き起こしを同梱。既存素材は形式・サイズ・パスを検査。 親 #574。依存 #587（PR #597）。先行ブランチ feat/587-gradient-animation からの差分のみ。
- 判断理由：同一オリジンの静的ファイルだけで再生できるようにするため。
- 検証：先行失敗後、教材・サイト26件成功、再生・一時停止を含む動画4件再確認。4種類を併載した章を検査・再構築・tar 展開し公開設定の CSP 下で確認。Ruff、Pyright 成功。生成には ffmpeg と ffprobe が必要。
- 残件の Issue：[#574](https://github.com/hrt-0522/Evertome/issues/574)
- 次の一手：担当者が依存順に差分をレビューする。自動マージは設定しない。

## 2026-12-18 11:04 UTC — #598

- 実施内容と理由：最終字幕まで表示するためシーク可能な一時ファイルに WebM を作り、長さを記録した。
- 検証：変更前の3秒を検出。修正後は4秒と最終字幕の表示を Chromium で確認、動画4件成功。
- 次の一手：[#589](https://github.com/hrt-0522/Evertome/issues/589) の試作章を再検査。
