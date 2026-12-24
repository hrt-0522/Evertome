# 648 — Codex

- Issue は [#648](https://github.com/hrt-0522/Evertome/issues/648)。ブランチは `refactor/648-review-routing`。起点は `8bec3a5`。
- Evertome Cloud で生成の設計、査読と再計画、出典検査、検証 CLI の内部構成を変更。#649、既存の本、運用設定、CI、配信、過去の ADR は対象外。

## 2026-12-24 07:16 UTC — 実装と差分レビュー

- 旧版の先頭一致では組立と全体設計の複合指摘を構成担当へ返せなかった。執筆・部分改稿・章再執筆 × タグ順2通りの実グラフ代役試験で6件失敗を確認。出典の対象が曖昧な acceptance と、自動一覧が欠けた完成ページも各1件失敗した。
- 新しい査読は assignments に担当とページを列挙する。旧形式は複合タグを順不同で展開。明示された対象外の章は同じ査読役に修正を求める。執筆・改稿の判断を共通化し、各周の routing.json に査読種別、根拠、対象、実行、設計版、原稿等の指紋、試行・周、改稿番号と前後の指摘を記録。担当と場所が同じ未解決事項は一度だけ回し、元の査読と再計画履歴を保つ。
- 組立の指摘は設計の修正や原稿の再査読だけでは消さない。組立障害を実測合格の保存前に反映する。改稿失敗後の復元、複数章の分離、チェックポイント再開、停止・新要件・手修正、親版と上限2回を維持。未送付の旧保留は版・原稿が一致したときだけ再評価する。古い記録に存在しない実行情報を補作しない。
- 原稿で手書きしない一覧を完成ページには引用順で一度だけ載せる。計画・執筆・査読で同じ規則を共有し、原稿・TSV・ページを照合。限定資料の正式な URN を HTTP(S) のみの検査が誤って拒んだため、既存生成器と URI の定義を共有し、キー不一致と不正形式を拒否。本内の図の相対 URL は画像フォルダ内のファイルだけを許し、組立・描画後に実在を確認。引用も資料表も使わない旧原稿の再構築を維持。URL の構文や対応の検査で資料の真偽までは保証できず、実際の主張との対応は引き続き出典査読の担当。

### 移動と依存

| 旧位置（generation/ 基準） | 新位置と責務 |
|---|---|
| domain/design.py | 独立コミット f13c764。domain/design/outline・detail・materials が型、cover が表紙、structure・practice・wording・reader・inspection が規則。旧公開名はパッケージで維持し、内部は定義元を参照。旧版との Pydantic JSON Schema 全件比較で一致 |
| application/review_returns.py と各フェーズの関門 | domain/review/findings・routing が正規化と純粋な判断。application/review/gate・returns・history が実行記録、進捗・保護、計画採否の履歴。既存の保存の口とロックを使用 |
| application/checks.py の出典照合 | domain/review/references が共通規則、application/review/bibliography が原稿・組立結果の検査。HTML 生成は application/site/ に残す |
| application/site/quality.py、entrypoints/verify_learning.py | 採用周・実測・査読の照合と、計画の親版・書籍・章・仕上げ・再構築の検証を各ファイル内で分離。CLI と合否の条件は維持 |
| tests/generation/ | domain/design/、domain/review/、application/review/ に対応する契約・判断・実グラフ試験。配置図、層、設計概要、設計資料サイトを更新 |

### 複雑度

[645 の計測コード](645-codex.md)をリポジトリ直下から `python /tmp/metrics645.py 8bec3a5 HEAD` で実行。対象列は同じ集計に下記のパス条件を追加。git ls-tree で各版の .py を列挙し、物理行は splitlines、関数は async を含む def から終端まで。AST で各関数の本体に1点と if・for・async for・while・例外ハンドラ・三項式・and/or の追加項各1点。内側関数・ラムダを外側に加算しない。同点はパスと名前の降順。

- 全体は src/evertome、生成はその下の generation。対象は entrypoints/verify_learning.py と generation 内の domain/{design.py,design/**,review/**}、application/{review_returns.py,review/**,checks.py,site/quality.py,phases/{write/nodes,revise/nodes,plan/repair}.py}。分割前後で同じパス集合を使用。

| 版 | 範囲 | ファイル | 物理行 | 関数 | 80行超 | 11以上 | 最大 | 上位3関数（点） |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 8bec3a5 | 全体 | 317 | 42078 | 2054 | 20 | 89 | 41 | verify 41、check_outline 35、practice_issues 34 |
| 今回 | 全体 | 334 | 42879 | 2112 | 17 | 83 | 33 | exercise 33、practice_problems 32、inspect_source 30 |
| 8bec3a5 | 生成 | 173 | 27077 | 1374 | 16 | 74 | 35 | check_outline 35、practice_issues 34、reader_errors 33 |
| 今回 | 生成 | 190 | 27825 | 1422 | 14 | 70 | 33 | exercise 33、practice_problems 32、inspect_source 30 |
| 8bec3a5 | 対象 | 8 | 3897 | 155 | 4 | 24 | 41 | verify 41、check_outline 35、practice_issues 34 |
| 今回 | 対象 | 25 | 4646 | 212 | 1 | 18 | 19 | consistent 19、measure 16、check_example 14 |

全体では17ファイル・801行増。対象で80行を超える残り1件は cover_plan（82行、1点）。verify 41→6、approved_chain 27→14、check_outline 35→6、practice_issues 34→8、reader_errors 33→11、write.gate 21→9、load_design 23→6、repair.commit 26→14、approval_errors 20→4。

## 2026-12-24 07:33 UTC — 検証と Draft PR への引き継ぎ

- Cloud で実グラフと代役を使用。開発中に開始した全体 `pytest -p local3 -q --tb=short` は 1,632 件合格、サブテスト92件合格、9件失敗。修正後に失敗9件の node ID をまとめて指定し9件すべて合格。全体を最終版で一括再実行はしていない。
- 内訳は文書生成前の差分1件、編集中のサーバー旧版通知1件、読み取り専用の uv キャッシュ2件、限定資料の URN 4件、本内の図1件。文書を再生成し、編集停止後に画面を確認。ビルドは `UV_OFFLINE=1 UV_CACHE_DIR=/workspace/scratch/uv` で実施。出典の2形式は実装を修正して否定例も追加した。
- Cloud の file:// 制限は `PYTHONPATH=/workspace/scratch` の一時 pytest 補助 local3・alternate（文書をループバック HTTP から開き、描画と関門の該当試験だけ既存 BrowserRenderer の offline=True を使用）で回避。掲載コードは既存のローカル lab-v1 を EVERTOME_LAB_RUNTIME で指定。リポジトリの試験の判定や CI 設定は変えていない。
- 関連試験は文書・画面・検証 CLI・計画・執筆・改稿など493件、限定資料ほか33件、対象章と上限の変更後の査読など70件、出典と再構築の修正後55件、関門と生成文書3件、限定資料の実験2件が合格（対象の重複あり）。FastAPI から OpenTelemetry の非推奨警告あり。
- `ruff check src tests scripts`、`ruff format --check src tests scripts`、`pyright`、`lint-imports`（14契約）、`python scripts/build_docs_data.py` 再実行で変更なし、設計パッケージの型注釈解決60件、`clients/web` の `npm run check`（312件）と `npm run build`、`git diff --check` 合格。依存方向、変更対象と旧版との差分を確認。
- 残件は [#648](https://github.com/hrt-0522/Evertome/issues/648) のレビュー。次は依頼元が Draft を確認し Ready 化・マージを判断する。実モデル、既存の本、運用反映、配信は実施していない。
