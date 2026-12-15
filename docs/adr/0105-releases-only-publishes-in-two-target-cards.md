# 0105. Releases は外に出すことだけにし、テスト公開と公開（本番）を 2 枚のカードに分ける

- 日付：2026-12-15
- 状態：採用（#547）。[0054](0054-split-book-settings-releases-and-global-settings.md) の「公開のページにバージョンの記録と控え」を置き換える

## 状況

本の「Releases」（[0054](0054-split-book-settings-releases-and-global-settings.md)）には、次の 3 つが 1 枚に並んでいた。本人（2026-12-15）は、テスト公開と本番の公開を分けた方がいいと言い、リリースの中のバージョンの記録は何なのか、要るのかと聞いた。

- 「公開する」の欄：公開の設定の今の値と公開用の名前、テスト公開と公開のボタン、公開の条件、公開の先ごとの今の中身と戻すボタンが、1 つの欄に縦に続く。どちらの先に何が出ているかを、一覧の行を読んで探す必要があった
- 「バージョンの記録」：本のフォルダの git の記録を新しい順に並べたもの。Changelog（[0063](0063-change-log-by-record-with-paragraph-diff.md)）が同じ記録を、章ごとの差分つきで並べている
- 控え（非公開の GitHub に送る先）の設定：めったに変えない本の設定

## 決定

1. Releases は外に出すことだけを置く。上に「公開の先」（公開の設定の今の値と、本の公開用の名前）、その下に「テスト公開」と「公開」の 2 枚のカードを左右に並べる（狭い画面では上下）
2. カードごとに、何のための先か・今出ているもの・ボタン・前に出したものに戻すを置く。公開の条件は、上げる前に見るものなので「公開」のカードに置く。押した結果と待ち時間の案内は 2 枚の下に出す
3. テスト公開と公開を別のページには分けない
4. バージョンの記録の一覧は Releases から外し、Changelog だけにする
5. 控えの設定は本の「Settings」の「控え」に移す。状態のページの控えの列から移る先も本の Settings にする

## 理由

- 公開は「テスト公開で確かめたものを、作り直さずに本番に上げる」流れ（[0047](0047-split-delivery-platform.md)）なので、2 つの先の今の中身を並べて見比べられるのがよい。別のページにすると、上げる前に今テスト公開に何が出ているかを見に行き来することになる
- 同じ記録を 2 か所に並べると、どちらを見ればよいか迷う。差分まで見られる Changelog に寄せる
- 控えは本を守るための設定で、外に出す操作ではない。本の設定（名前・ID・コードの検証・本を消す）と同じ「めったに変えないもの」にまとめる
- 配布の基盤のトップ（[0102](0102-platform-summaries.md)）や Console Home の環境の見せ方と、カードの形をそろえられる（AWS Amplify・Vercel の環境ごとの表示も同じ形）

## ほかの案

- **テスト公開と公開を別のページ（タブ）にする**：ページは短くなるが、上げる前に両方を見比べられない
- **記録の一覧を Releases に残し、Changelog へのリンクだけにする**：一覧が 2 つ残る
- **控えを Releases に残す**：控えは公開と関係なく、公開しない本でも要る

## 結果

- `components/book/PublishPanel.tsx` を「公開の先」と 2 枚のカード（`TargetCard`）に組み直した。`VersionHistoryPanel.tsx` をやめ、控えは `components/book/BackupPanel.tsx` にして本の Settings に置いた
- 記録の一覧の言葉（もっと見る・さらに古い記録を読むなど）を辞書から消した。Changelog の一覧は前からある「さらに古い記録」で古い記録を足す
- 画面のテスト（test_screen_publish・test_screen_versions・test_screen_status・test_screen_language）、[design/ui.md](../design/ui.md)、使い方（公開する・バージョンの記録と変更の記録・設定・画面ごとの部品・言葉の対応表）を直した
- PDF の書き出し（#128）は、作るならリリースと一緒に作り Releases から落とせるようにする。この決定には入れない

## 出典

- AWS Amplify Hosting のブランチごとのデプロイ：https://docs.aws.amazon.com/amplify/latest/userguide/multi-environments.html
- Vercel のプレビューと本番の環境：https://vercel.com/docs/deployments/environments
