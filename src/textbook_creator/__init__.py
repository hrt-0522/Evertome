"""Textbook Creator：要件定義から、計画・執筆・仕上げまでを自動で回して教科書を作る。

最初の分野は技術（技術書）。ほかの分野は「分野の設定」として足していく。

- workflow/：グラフを止まらずに動かし、記録を残す（ワークフローの形は決めない）
- adapters/：外部とのつながり（Claude Agent SDK・通知・作り物のセッション）
- application/：ユースケース（ループの組み立てと、続きから動かす判断）
- common/：どの層からも使う道具
- book/：技術書の作り方（要件定義・計画・実行・仕上げ・修正）と、本の一覧
- server/：画面のサーバー
- entrypoints/：textbook コマンド・launchd の設定・部品の組み立て

依存の向きは entrypoints → server → book → application → workflow → common の一方向。
内側は adapters を知らない（pyproject.toml の import-linter の契約で検査する）。
"""
