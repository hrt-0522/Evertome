# 開発の文書

Textbook Creator そのものを作るための文書です。アプリの使い方は、アプリに同梱した [src/textbook_creator/manual/](../src/textbook_creator/manual/index.md) にあります（ADR 0033）。アプリのエージェントは docs/ を読みません。

## 鮮度の決まり

文書は「いつ古くなるか」で分けて置きます。

| 種類 | 置き場所 | いつ直すか |
| --- | --- | --- |
| 今を表す | [product/vision.md](product/vision.md)、[design/](design/overview.md)、[architecture/](architecture/layers.md)、[development/](development/contributing.md)、[operations/](operations/slo.md) | コードを変えた PR で一緒に直し、いつも最新にする（CI の「文書の鮮度」が確かめる。対応は [development/contributing.md](development/contributing.md) 0.1 節）。経緯や「いつ決めたか」は書かず、ADR に任せる |
| 記録 | [adr/](adr/README.md)、[history.md](history.md)、[operations/incidents/](operations/incidents/README.md)（障害の振り返り） | 書き足すだけ。決めたことが変わったら新しい ADR を足し、前の ADR は「置き換えられた」にして残す |
| 時点の見通し | [product/roadmap/](product/roadmap/README.md)（日付の名前のファイル）、[site/basic-design-v2.html](site/basic-design-v2.html)（構想の基本設計） | ある日付の時点で見た先の話。あとから書き換えない。新しい見通しは新しいファイルにし、一覧に「いまのバージョン」と、前のバージョンがどうなったか（達成・取りやめ）を書く |
| 進み具合 | [GitHub Issue](https://github.com/hrt-0522/textbook-creator/issues) | 残タスクは Issue だけで持つ（docs/todo.md はやめた）。14 日動きのない Issue には毎日の見回りが「見直し」の印を付ける（自動では閉じない）。決めることはラベル question、コードの構成は architecture |

## 揃える文書（目次）

文書は標準の型に合わせて 32 本そろえます。型は [arc42](https://arc42.org/overview) の 12 節に、品質の要件（[ISO/IEC 25010](https://www.iso.org/standard/78176.html)）、要件（ISO/IEC/IEEE 29148）、運用と守りの文書、この道具に要る観測・評価・データの設計を足したものです。ほかのアプリにも同じ表を持ち込み、要らない文書も行を消さずに理由を書きます（書き忘れと「要らないと決めたもの」を区別するため）。

「場所」の列には、次のどれかを必ず書きます。足りない部分がある文書は、リンクと「まだ」を両方書きます。tests/docs がこの決まりを確かめます。

- ある：文書へのリンク
- まだ：`まだ：#Issue の番号`
- 要らない：`要らない：理由`

| 区分 | 文書 | 書くこと | 型 | 場所 |
| --- | --- | --- | --- | --- |
| 製品と要件 | 製品の目的 | 何を作り、何をやらないか | arc42 1 節 | [product/vision.md](product/vision.md) |
| 製品と要件 | 利用者と関係者 | 誰が、どんな場面で使い、何を期待するか | arc42 1 節・29148 | [product/stakeholders.md](product/stakeholders.md) |
| 製品と要件 | 機能の要件 | できることの全部。API の操作と対応させる | 29148 | [product/requirements.md](product/requirements.md) |
| 製品と要件 | 品質の要件 | 品質特性ごとの目標と、確かめ方の場面 | arc42 10 節・ISO/IEC 25010 | [product/quality.md](product/quality.md) |
| 製品と要件 | 制約 | 規約・サブスク・動く OS・外部サービスなど、選べないこと | arc42 2 節 | [product/constraints.md](product/constraints.md) |
| 製品と要件 | ロードマップ | 時点の見通し | ― | [product/roadmap/](product/roadmap/README.md) |
| アーキテクチャ | 文脈と範囲 | 外とのつながり（Claude・GitHub・Cloudflare・Tailscale・Web の取得など） | arc42 3 節 | [architecture/context.md](architecture/context.md) |
| アーキテクチャ | 解決の方針 | 全体の考え方を 1 枚で | arc42 4 節 | [architecture/solution-strategy.md](architecture/solution-strategy.md)・[architecture/build-vs-buy.md](architecture/build-vs-buy.md)（自作と既製の対比） |
| アーキテクチャ | 構成要素 | 層・モジュールと、層をまたぐ約束 | arc42 5 節 | [architecture/layers.md](architecture/layers.md)・[architecture/folders.md](architecture/folders.md)・[architecture/contracts.md](architecture/contracts.md)・[architecture/migration.md](architecture/migration.md)・[design/workflow-engine.md](design/workflow-engine.md) |
| アーキテクチャ | 実行時の振る舞い | 主な場面での動き | arc42 6 節 | [design/overview.md](design/overview.md)・[design/phases/](design/phases/requirements.md)・[design/chat.md](design/chat.md)・[design/decision-ledger.md](design/decision-ledger.md)・[design/link-visits.md](design/link-visits.md)・[design/book-site.md](design/book-site.md)・[site/detailed-design.html](site/detailed-design.html) |
| アーキテクチャ | 配置 | どこで何が動くか（今の Mac と、将来の EC2） | arc42 7 節 | [architecture/deployment.md](architecture/deployment.md) |
| アーキテクチャ | 横断の考え方 | ログイン・閉じ込め・誤りの扱い・止めない・モデルの選び方 | arc42 8 節 | [architecture/crosscutting.md](architecture/crosscutting.md)（詳しくは [design/never-stop.md](design/never-stop.md)・[design/human-interaction.md](design/human-interaction.md)・[design/models.md](design/models.md) など） |
| アーキテクチャ | 決定の記録 | なぜそう決めたかと、どう変わってきたか | arc42 9 節 | [adr/](adr/README.md)・[history.md](history.md) |
| アーキテクチャ | リスクと技術的負債 | 分かっている問題と借り | arc42 11 節 | [architecture/risks.md](architecture/risks.md) |
| アーキテクチャ | 用語集 | 道具の言葉（周・試行・関門・台帳・修正項目など） | arc42 12 節 | [architecture/glossary.md](architecture/glossary.md) |
| 詳細設計 | データの形 | books/ と runs/ のファイルの形・バージョン・残す期間 | ― | [design/data.md](design/data.md) |
| 詳細設計 | API | 資源と操作、誤りの形 | OpenAPI | [design/api.md](design/api.md)・[api/openapi.json](../api/openapi.json)・[site/api-reference.html](site/api-reference.html) |
| 詳細設計 | 入口ごと | 画面・デスクトップ・モバイル・CLI・MCP | ― | [design/clients/](design/clients/README.md) |
| 詳細設計 | 画面 | 画面と操作、部品と見た目の決まり | ― | [design/ui.md](design/ui.md)・[design/components.md](design/components.md) |
| 詳細設計 | 観測の設計 | トレース・メトリクス・ログの出し方と置き場 | OpenTelemetry | [design/observability.md](design/observability.md) |
| 詳細設計 | 評価の設計 | ループの中の関門と、外からの採点 | ― | [design/evaluation.md](design/evaluation.md) |
| 詳細設計 | 配布の設計 | 公開できる本のバージョンを作って渡し、テスト公開・公開・戻すを生成から分ける | OpenTelemetry の CI/CD の規約、DORA | [design/delivery.md](design/delivery.md) |
| 詳細設計 | セキュリティ | 脅威・鍵と秘密・閉じ込め・外からの入口 | 脅威モデル | [design/security.md](design/security.md) |
| 品質の確かめ | テストの方針 | テストの種類の使い分けと、CI で回すもの | ― | [development/testing.md](development/testing.md) |
| 運用 | 運用の手順 | 起動・更新・控え・公開・止まったときの対応 | 手順書 | [operations/runbook.md](operations/runbook.md) |
| 運用 | GitHub の設定 | main を守るルールセットと当て方 | 手順書 | [operations/github.md](operations/github.md) |
| 運用 | ID 提供元 | Auth0 の用意・当て方・戻し方 | 手順書 | [operations/identity-provider.md](operations/identity-provider.md) |
| 運用 | 監視の目標 | 何を見て、どうなったら知らせるか | SLO | [operations/slo.md](operations/slo.md) |
| 運用 | 障害の振り返り | 起きたこと・原因・直したこと | ポストモーテム | [operations/incidents/](operations/incidents/README.md) |
| 運用 | リリースとバージョン | バージョンの付け方と変更の記録 | ― | [development/releases.md](development/releases.md) |
| 利用者向け | 使い方 | アプリに同梱する手引き | ― | [src/textbook_creator/manual/](../src/textbook_creator/manual/index.md) |
| 利用者向け | README | 入れ方・動かし方 | ― | [README.md](../README.md) |
| 開発 | 開発の決まり | Issue・ブランチ・コミット・PR | ― | [development/contributing.md](development/contributing.md) |
| 開発 | 文書の決まり | 鮮度の分け方と、この目次 | ― | [README.md](README.md) |
| 開発 | 依存とライセンス | 使っている部品とライセンス | ― | [development/dependencies.md](development/dependencies.md) |

図で見たいとき（クラス図・シーケンス図など）は [site/index.html](site/index.html) を開きます。
