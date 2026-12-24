# Issue 646 — Codex

- Issue [#646](https://github.com/hrt-0522/Evertome/issues/646) と [#645](https://github.com/hrt-0522/Evertome/issues/645) を同じ Draft PR で扱う。
- ブランチ `fix/645-646-review-recovery`。668afa2 起点。依頼元の了解で push 前に codex/ から改名。
- 変更範囲は数直線の凡例、設計・原稿・実描画の検査と担当別の差し戻し。集計方法と複雑度は [645 のメモ](645-codex.md)。

## 2026-12-24 01:47 UTC — Draft PR 用の引き継ぎ

- 実施内容と判断理由。数値の照合だけでは印の逆転や色違いを通していた。構成、詳細、執筆、改稿、査読、SVG と実表示検査で line_contract.py の指標・印・形・色を共有。設問と補足は詳細、本文だけの誤記は執筆、描画自体の欠陥は組立へ分ける。初期値の重なり、指標名のみの説明、明示要件の衝突も検査。
- 修正前に静的 SVG の色違いを見逃すこと、改稿の部分修正・全章書き直しで初出の設計指摘が消えることを再現。原稿復元後に初めての差し戻しを作り、再計画後に元依頼のIDと根拠を内容・出典の両者が確認した単章の依頼だけ閉じる。複数ページで対象を特定できない指摘は推定で他章へ配らず保留。対象外の章を巻き込む全体規約の変更は部分再計画で行わない。
- 色・形・桁指定の機械判定は明確な日本語表現を対象とする。任意の言い換えや文脈は査読でも照合する。
- 残件の Issue は [#646](https://github.com/hrt-0522/Evertome/issues/646)。次は依頼元が Draft 差分と CI を確認し、Ready 化以降と運用検証を判断する。

### 検証

- Cloud の .venv で pytest。tests/generation/application の test_review_recovery、test_number_lines は計19件（オフライン Chromium で静的 SVG と操作後を含む）。test_series 16件。工程別の plan、write、finish、revise、test_revisions、test_review_returns、辞書・固定文の関連試験240件。変更後に計画・改稿など150件を再確認。各実行には重複がある。
- tests/docs 124件合格（依存元の非推奨警告1件）。Cloud の file:// 制約のため文書表示は一時的なループバック HTTP、test_gate_records はオフライン描画。リポジトリの判定は変更していない。
- ruff check と format --check（src tests scripts）、pyright、lint-imports 14規則、git diff --check、scripts/build_docs_data.py 再生成、clients/web の npm run check（312件）と npm run build を確認。
- 変更範囲を対象にし Python 全スイートは未実施。実モデル・既存の本・運用反映・公開・Ready 化・マージは依頼範囲外。Draft CI は PR 作成後に Issue へ記録する。
- 01:52 UTC 追記。site/test_lessons と generation/domain が214件合格。test_review_recovery、test_review_returns、test_number_lines、test_practice_graph の合同実行は45件合格、キャッシュ指定のない掲載コード1件をスキップ。Cloud の検証用 lab-v1 キャッシュを EVERTOME_LAB_RUNTIME に指定してその1件も合格。最終差分で上記19件を再確認した。
