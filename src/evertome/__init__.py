"""Evertome：要件定義から、計画・執筆・仕上げ・修正までをエージェントのループで回して、本のような長くて正確な文書を作り、直し続ける。

最初の分野は技術（技術書）。ほかの分野は「分野の設定」として足していく。

- workflow/：グラフを止まらずに動かし、記録を残す（ワークフローの形は決めない）
- domain/：本の規則（本のフォルダの置き場所、設計書・台帳・修正項目の形と決まり、ports）
- application/：ユースケース。技術書の作り方のフェーズ（要件定義・計画・実行・仕上げ・修正）と、
  ループの組み立て・続きから動かす判断
- adapters/：外部とのつながり（Claude Agent SDK・本のフォルダの読み書き・書き出し・通知・作り物）
- common/：どの層からも使う道具
- server/：画面のサーバー
- entrypoints/：textbook コマンド・launchd の設定・部品の組み立て

依存の向きは entrypoints → server → application → domain・workflow → common の一方向。
内側は adapters を知らない（pyproject.toml の import-linter の契約で検査する。移行中の例外は
docs/architecture/migration.md）。
"""
