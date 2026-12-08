# 開発の文書

Textbook Creator そのものを作るための文書です。アプリの使い方は、アプリに同梱した [src/textbook_creator/manual/](../src/textbook_creator/manual/index.md) にあります（ADR 0033）。アプリのエージェントは docs/ を読みません。

## 鮮度の決まり

文書は「いつ古くなるか」で分けて置きます。

| 種類 | 置き場所 | いつ直すか |
| --- | --- | --- |
| 今を表す | [product/vision.md](product/vision.md)、[design/](design/overview.md)、[architecture/](architecture/layers.md)、[development/](development/contributing.md) | コードを変えた PR で一緒に直し、いつも最新にする（CI の「文書の鮮度」が確かめる。対応は [development/contributing.md](development/contributing.md) 0.1 節）。経緯や「いつ決めたか」は書かず、ADR に任せる |
| 記録 | [adr/](adr/README.md)、[history.md](history.md) | 書き足すだけ。決めたことが変わったら新しい ADR を足し、前の ADR は「置き換えられた」にして残す |
| 時点の見通し | [product/roadmap/](product/roadmap/README.md)（日付の名前のファイル）、[site/](site/index.html) の v2 の構想 | ある日付の時点で見た先の話。あとから書き換えない。新しい見通しは新しいファイルにし、一覧に「いまの版」と、前の版がどうなったか（達成・取りやめ）を書く |
| 進み具合 | [GitHub Issue](https://github.com/hrt-0522/textbook-creator/issues) | 残タスクは Issue だけで持つ（docs/todo.md はやめた）。14 日動きのない Issue には毎日の見回りが「見直し」の印を付ける（自動では閉じない）。決めることはラベル question、コードの構成は architecture |

## 目次

| 知りたいこと | 開く文書 |
| --- | --- |
| 何を作るか | [product/vision.md](product/vision.md) |
| この先の計画 | [product/roadmap/](product/roadmap/README.md)（いまの版へのリンクがある） |
| フェーズとエージェントの全体像 | [design/overview.md](design/overview.md) |
| フェーズごとの作り | [design/phases/](design/phases/) の requirements・execution・finishing・revision |
| 決めごと台帳・測り方・モデル | [design/decision-ledger.md](design/decision-ledger.md)・[design/evaluation.md](design/evaluation.md)・[design/models.md](design/models.md) |
| 見に行ったリンクの記録 | [design/link-visits.md](design/link-visits.md) |
| ループを止めない仕組み・人とのやり取り | [design/never-stop.md](design/never-stop.md)・[design/human-interaction.md](design/human-interaction.md) |
| API と入口（画面・デスクトップ・モバイル・CLI・MCP） | [design/api.md](design/api.md) |
| 入口ごとの設計（画面・デスクトップ・モバイル・CLI・MCP） | [design/clients/](design/clients/README.md) |
| 画面・チャット欄・本のサイト | [design/ui.md](design/ui.md)・[design/chat.md](design/chat.md)・[design/book-site.md](design/book-site.md) |
| エンジンに足すもの | [design/workflow-engine.md](design/workflow-engine.md) |
| 層と依存の向き・どこに何を置くか | [architecture/layers.md](architecture/layers.md)・[architecture/folders.md](architecture/folders.md)・[architecture/contracts.md](architecture/contracts.md)・[architecture/migration.md](architecture/migration.md) |
| 直すときの手順・コミット・PR | [development/contributing.md](development/contributing.md) |
| なぜそう決めたか | [adr/](adr/README.md) |
| どう変わってきたか | [history.md](history.md) |
| 図で見る（クラス図・シーケンス図など） | [site/index.html](site/index.html) |
