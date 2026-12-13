# Evertome ユーザーガイド

Evertome は、要件書から、本のような長くて正確な文書（教科書・資格対策本など）を作り、作ったあとも直し続ける道具です。章立て・執筆・検査・直しは、Claude のエージェントがループで進めます。あなたは画面で要件を伝え、要所で判断します。

このガイドは、画面の使い方の正本です。画面の右のチャット欄のエージェント（AI）も、このガイドと開いている本のフォルダだけを読んで答えます。

## はじめての方へ

上から順に読むと、本を 1 冊作るところまで進めます。

| 読むもの | 分かること | 目安 |
|---|---|---|
| [Evertome とは](getting-started/what-is-evertome.md) | 何をする道具か、どこまでがエージェントの仕事で、どこがあなたの仕事か | 5 分 |
| [準備する](getting-started/setup.md) | 動く環境、入れ方、エージェントのログイン、画面の開き方 | 15 分 |
| [画面の見方](guides/navigation.md) | 左のメニュー、英語と日本語、URL、チャットのボタン | 5 分 |
| [チュートリアル：作り物の本で一周する](getting-started/tutorial.md) | 利用枠を使わずに、本を作ってから直すまでを画面で通す | 15 分 |
| [本物の本を作る](getting-started/first-book.md) | 要件定義の答え方、動いているあいだに見るところ、終わったあとにすること | 10 分 |

## しくみ（考え方）

画面の操作の裏で何が起きているかの説明です。なぜこう動くのかを知りたいときに読みます。

- [フェーズとループ](concepts/phases-and-loop.md)：5 つのフェーズ、Start と Stop、実行・グラフ・ノード・役
- [章の書き方と検査](concepts/writing-and-checks.md)：書く → 検査 → 関門の周、章の状態、表紙の本文、コードの検証
- [修正項目と直すループ](concepts/revisions.md)：修正項目の入口、振り分け役、状態、章を書き直す項目
- [決めごと台帳](concepts/ledger.md)：本全体でぶれてはいけないことを守るしくみ
- [バージョンの記録と公開](concepts/versions-and-publishing.md)：本の履歴、控え、リリース、Reading Room

## 作業ごとの手順

やりたいことから探します。

| やりたいこと | 読むもの |
|---|---|
| 本を作る・名前を変える・消す | [本を作る・管理する](guides/books.md) |
| 要件を伝える、要件書を直す | [要件定義](guides/requirements.md) |
| 進み具合を見る、Start・Stop する、素材を置く | [概要と進み具合](guides/overview.md) |
| 設計書と章を読む | [設計書と章](guides/design-and-chapters.md) |
| エージェントが何をしたかを調べる | [実行・トレース・参照したリンク](guides/runs-and-traces.md) |
| 仕上げの報告を読む | [仕上げ](guides/polish.md) |
| 本を直す | [修正](guides/revisions.md) |
| 用語や表記の決めごとを見る・変える | [決めごと台帳](guides/ledger.md) |
| チャットで聞く・直したいことを伝える | [チャット欄](guides/chat.md) |
| 本を Web に公開する | [公開する](guides/publish.md) |
| 履歴を見る、控えを取る | [バージョンの記録と変更の記録](guides/versions.md) |
| 本を採点する | [採点する](guides/evaluate.md) |
| 言語・ログイン・利用枠・Mac の設定 | [設定・ログイン・利用枠](guides/settings.md) |
| 道具を新しくする | [道具を更新する](guides/update.md) |

## 困ったとき

- [トラブルシューティング](troubleshooting.md)：動かない、止まらない、失敗した
- [よくある質問](faq.md)
- [画面に出るエラー](reference/errors.md)

## リファレンス

- [画面ごとの部品](reference/screens.md)：全部のページの、全部の部品とボタン（URL つき）
- [画面の言葉（日本語と英語）](reference/ui-labels.md)：英語の画面で使うときの対応
- [内部の値と知らせ](reference/values.md)：ファイルの値と画面の言葉、帯の「最後の知らせ」
- [コマンド](reference/commands.md)
- [本のフォルダの中身](reference/book-folder.md)
- [用語集](reference/glossary.md)

## このガイドの書き方

- 「」で囲んだ言葉は、画面に出る言葉（ボタン・ページ・見出し・札・知らせ）をそのまま書いたものです。画面のソースとずれていないかを、テストで確かめています
- 左のメニュー・タブ・パンくず・ページの題は、英語で出ます（例：「Revisions」）。中身（説明・表・ボタン）は日本語です。全体の「Settings」で English を選ぶと中身も英語になります。そのときは [画面の言葉（日本語と英語）](reference/ui-labels.md) で読み替えます
- `/books/<本>/revisions` のような書き方は、画面の URL です。`<本>` には本の ID（フォルダ名）が入ります
- このガイドは、画面の左のメニューの「User guide」からも読めます（同じ Markdown を画面に出しています）
- 写真は補助です。写真がなくても、文だけで全部が分かるように書いています。写真は、作り物の本で撮った日本語の画面です
