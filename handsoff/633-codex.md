# Issue 633 — Codex

- [Issue #633](https://github.com/hrt-0522/Evertome/issues/633)
- ブランチは `fix/633-verification-start`。#632 反映済みの main e1e521a から作成。
- 対象は検証 CLI の初期化と別プロセスの回帰試験。運用環境、既存の本、公開設定、監査の合否基準には変更なし。

## 2026-12-23 04:12 UTC — Draft PR の準備

- 通常の CLI と同様、検証コマンドの main で引数解析後に configure_span_files() を呼ぶ。pytest は自分のプロセスで初期化するため、別プロセスの python -m で修正前に保存先未設定の例外を再現した。
- 一時ディレクトリの sitecustomize でログインとモデル、描画を代役にした。試験の調整中に simulate=False が代役指定を上書きして未認証で待機したため停止。代役を強制し、実 SDK の環境組み立てを禁止した。実モデルによる生成はしていない。
- 修正後は計画・執筆・仕上げ・改稿の実グラフを完走し、4実行の記録を確認。監査は代役を正しく不合格とした。別途、未認証時は作成前に停止、要件未達時は計画4周後も未解決を残して執筆で停止し、いずれも終了値1を確認。
- pytest の検証 CLI・通常 CLI・workflow/tracing は25件合格（既存の非推奨警告1件）。Ruff、Pyright、lint-imports、git diff --check 合格。実運用の試験は本人が進行中のため重複実行せず。全件試験は未実施。
- 残件は [#633](https://github.com/hrt-0522/Evertome/issues/633)。本人が Draft PR と運用側の結果を照合する。マージ、配布は行わない。
