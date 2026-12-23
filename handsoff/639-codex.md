# 639 — Codex

- [Issue #639](https://github.com/hrt-0522/Evertome/issues/639) と [担当宣言](https://github.com/hrt-0522/Evertome/issues/639#issuecomment-7982028648)
- Evertome Cloud の `fix/639-lesson-order`。#638 反映後の main 3bfeef8 から作成。
- 対象は生成側の設計、執筆・査読指示、静的教材、実測、関連テストと文書。既刊・検証本・既存原稿・運用・公開設定は変更していない。

## 2026-12-23 06:32 UTC — 修正と検証

- 修正前に複合試験が新しい指定を受理できず失敗。main のソースを一時領域で動かした旧形式の例でもエラーゼロで演習が図より先、結論が途中式より先、共通手順と排他的な二条件に直列の矢印が2本だった。
- #622 の図、#629 の固定順、#632 の単位なしの数値表示、句点・誤答理由の固定が原因。#638 の開閉とは別。構成から同じ説明内の図、解答順、単位まで照合し、計画の不備は確定前に担当へ返す。上限で未達なら記録する。別段落の挿入は原稿で直す。必須条件や漏れは誤り、任意の補足整理は提案とする。
- 図の分岐は共通手順の末尾から一段。既定の直列・図が後・結果が先は維持。数列では各試行後の昇順を自動生成し、紙上では why に書いた途中式を先にできる。原文の意味、途中式の内容、排他性、補足に新情報があるかは査読でも検査する。
- 代役と一時データのみ。Chromium はオフラインの仮想オリジンとループバックを使用。JS 有無、320px、解答開閉、単位、異なる誤答、図の前後・分岐、SVG の改変検出と再構築を確認。計画不備からの修正、執筆・査読・改稿と再検査も実グラフで確認。
- pytest の対象別結果（重複を除く）。generation/application の site/test_lessons.py と phases/plan は55件。途中で動画に分岐処理が混入し2件失敗したため除去し全55件再確認。test_practice_graph.py は掲載コード実行の別件1件を除く10件。test_series.py は実グラフを含む14件と追加2件、更新した複合試験も再確認。generation/domain/test_materials.py は12件。tests/docs は124件（依存の非推奨警告1件）。文書の file URL は Cloud の既存テスト補助でループバックに置換。
- ruff check と format --check（src tests scripts）、pyright、lint-imports（14契約）、node --check（inline.js、series.js）、git diff --check に合格。scripts/build_docs_data.py で生成差分なし。差分をレビューし最新 main と分岐元の一致を確認。
- 関連範囲に限定しフルスイート未実施。依頼により外部 AI・実モデルの実行、マージ、Ready 化、運用反映、配信は行わない。
- 残件の Issue は [#639](https://github.com/hrt-0522/Evertome/issues/639)。Draft PR の URL と CI 結果は同 Issue に追記。次は依頼元が差分を確認して取り込みを判断する。
