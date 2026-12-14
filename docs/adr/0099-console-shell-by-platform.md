# 0099. 画面の外枠をコンソールの形にし、案内を 4 つの基盤で分ける

- 日付：2026-12-14
- 状態：採用（#511）。[0048](0048-two-level-navigation-and-path-urls.md) の「全体」の項目の並びと、[0065](0065-english-place-names-japanese-content.md) の本の中の区切り（Build・Review・Deliver）を置き換える

## 状況

本人（2026-12-14）は、画面が分かりにくいと感じていた。左のメニューにページを平らに並べているだけで、どこに何があるかが仕組みと結びつかない。AWS マネジメントコンソールのように、全体から各サービスへ入る形にしたい、と言った。

サーバーは、生成・評価・観測・配布の 4 つの基盤を第一の分け方にする（[0091](0091-platforms-first-layers-inside.md)）。一方、画面の本の中の案内は「Build・Review・Deliver」という作業の段で分けていて、サーバーの分け方と食い違っていた。採点（評価の基盤）は成果物のページ（配布）の中にあり、トレース（観測）は全体の項目に 1 つ並ぶだけだった。

イメージ画像（2026-12-14、プロジェクトのファイル drafts/console-mock/）を本人が見て、この形で作ると決めた。そのとき、仕上げ（Polish）を評価に入れた案に、本人が「仕上げは生成の中の最終確認ではないか」と指摘した。ループの中の確かめは生成で、評価は外からの採点だけ（[0038](0038-split-gate-and-external-grading.md)）なので、仕上げと修正は生成に入れる。

## 決定

1. **上の帯**をどのページにも出す（広い画面）。左に道具の名前と「Platforms」（4 つの基盤へ飛ぶ選択）、右にサーバーの様子・あなたの番の数・使い方・ログアウト。AWS のコンソールの上の帯（サービスの選択・地域・アカウント）と同じ役目
2. **全体の左の案内**：Books・Status・見出し「Platforms」の下に Generation・Evaluation・Observability・Delivery・Settings・User guide。基盤を押すと、その基盤のトップ（`/generation` など）が開き、その基盤の中のページが案内の中に開く（今は Observability の下の Traces）。トレースのパンくずは Observability › Traces › 試行
3. **基盤のトップ**：基盤がすることの説明と、本をまたいだページの入口と、本ごとの入口（その基盤で本 1 冊を見るページ）を並べる。本をまたいだ要約（数・推移）は #514 で足す
4. **本の中の左の案内**の区切りを、作業の段から基盤にする：Generation（Requirements・Design docs・Chapters・Runs・Polish・Revisions・Decisions・Visited links）・Evaluation（Scores）・Observability（Traces）・Delivery（Artifacts・Releases・Changelog）・区切り線の下に Settings
5. 採点を成果物のページから出して、評価の基盤の「Scores」（`/books/<本>/scores`）にする。成果物は読む・書き出すだけにする
6. 本の中の Observability の「Traces」は、本の中に写しを作らず、本で絞った全体のトレースへ飛ぶ（[0048](0048-two-level-navigation-and-path-urls.md) と同じ考え）。外へ出ることを ↗ の印で示す
7. 名前は今までどおり `lib/router.ts` の定数に置く（`PLATFORM_LABELS`・`SHELL_LABELS.platforms`）。チャット欄に渡す今いるページにも `platform`・`scores` を足す

## 理由

- 画面の分け方とサーバーの分け方がそろうと、「どのページがどの仕組みのものか」が案内から分かる。仕組みを学ぶ道具としても読みやすい
- AWS のコンソールは、サービス（基盤）を第一の分け方にし、サービスの中に左の案内を持つ。使う人は「何をしたいか」より先に「どの仕組みか」を選ぶことが多い道具に向いている
- 採点は「外から点を付ける」もので、成果物を読む・書き出すこととは役目が違う。分けておけば、評価の基盤の推移（#506）を同じページに足せる
- 上の帯に基盤の切り替えとあなたの番を置けば、どのページからでも 1 回で別の基盤へ移れ、待っていることに気づける

## ほかの案

- **作業の段（Build・Review・Deliver）のまま**：使う人の作業の流れには合うが、サーバーの分け方と食い違い、採点やトレースの置き場が説明できない。採らない
- **本の中にも観測のページ（トレース・費用）の写しを作る**：本の中だけで済むが、同じ画面が 2 つになり、直すたびに 2 か所を直す。0048 の考えを守り、本で絞った全体の画面へ飛ぶ
- **基盤のトップを作らず、Platforms から直接各ページへ飛ぶ**：今は基盤の中のページが少ないので足りるが、AWS の形（サービスのトップに要約と入口）にそろえ、#514 で要約を足す場所を先に作る

## 結果

- `AppShell` に上の帯（`TopBar`）を足し、左の案内を 3 つの文脈（全体・開いた基盤・本の中）で出し分ける
- 基盤のトップ（`PlatformPage`）と採点のページ（`ScoresPage`）を足した
- 使い方（navigation・screens・ui-labels・evaluate）と画面の設計書（ui.md）を直した
- 本人が使い方をまだつかめていないので、使い方の「画面の見方」に 4 つの基盤の表を足した

## 出典

- AWS マネジメントコンソールのナビゲーション：https://docs.aws.amazon.com/awsconsolehelpdocs/latest/gsg/getting-started.html
- Cloudscape Design System, Side navigation：https://cloudscape.design/components/side-navigation/
