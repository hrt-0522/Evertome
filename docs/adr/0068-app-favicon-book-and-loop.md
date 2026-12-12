# 0068. 画面のファビコンを「開いた本とループ」にし、SVG から作る

- 日付：2026-12-12
- 状態：採用（#413）

## 状況

画面（web/）のファビコンは、水色の角丸に 2 つの点を線で結んだ形だった。グラフのノードとつながり、つまりエンジン（graphloop）を表す絵で、この道具が「エージェントのループを回して教科書を作る」ものだとは伝わらない。絵は web/index.html に data URI で埋め込まれていて、SVG を読めないブラウザ（古い Safari など）とホーム画面に置いたときの絵はなかった。

同じ日に、配布のサイト Reading Room のファビコンを「青の角丸に白い開いた本」に決めた。Reading Room は別のリポジトリに分ける（#410）ので、そちらの絵はそちらに置く。

## 決定

1. 絵は本人が選んだ案 T3：**黒（#0a0e16）の角丸に白い開いた本、そのまわりを水色（#22d3ee）のループの矢印が回る**。本の形は Reading Room と同じにして仲間に見せ、地の色（黒と青）とループの有無で見分ける。色は画面の暗い地と強調の色に合わせた
2. 元の絵は `web/src/assets/icons/icon.svg` の 1 つだけ。`favicon.ico`（16・32・48）と `apple-touch-icon.png`（180、角丸なし）は `scripts/build_favicons.py` が Chromium（Playwright）で SVG から描いて作る。手で描いた画像は置かない。3 つはまとめてコミットする
3. index.html はこの 3 つを指し、Vite が `assets/` に指紋つきの名前で書き出す。サーバーは今の `/assets` の配り方のまま配る（サーバーのコードは変えない）

## 理由

- 道具の中身は「ループで本を作る」こと。グラフは作り方の一部で、使う人が見るのは本とループ
- 今のブラウザは SVG を使い、使えないものは ICO を使う。iPhone・iPad のホーム画面は apple-touch-icon しか読まない。この 3 つで主なブラウザと端末に足りる（Evil Martians の「How to Favicon」が勧める組から、ホーム画面のアプリ用の manifest を除いたもの）
- 元を 1 つにしてスクリプトで作れば、絵を変えたときに大きさごとにずれない。ICO は PNG をそのまま入れる形にし、画像のライブラリを増やさない（Playwright は画面のテストで既に使っている）
- `assets/` に置けば、名前に中身の指紋が付くので、絵を変えたときにブラウザの古い控えが残らない

## ほかの案

- 案 T1（水色の地に黒い本、色違いだけ）：Reading Room と小さいと見分けにくい
- 案 T2（本の上に光の印）：16 px でいちばん読みやすいが、光の印は AI の道具でよく使われ、この道具らしさが出ない
- `web/public/` に置いて根（/favicon.ico）から配る：ブラウザが黙って /favicon.ico を読みにいく分も拾えるが、サーバーに根のファイルを配る道を足す必要があり、指紋も付かない。index.html が指していれば足りる
- manifest（ホーム画面に置くアプリの設定）と 192・512 の PNG：この画面はアプリとして入れて使う形ではない。デスクトップとモバイルの入口（Tauri）は自分のアイコンの組を持つので、そのときに同じ SVG から作る

## 結果

- 絵を変えるときは icon.svg を直し、`uv run python scripts/build_favicons.py` と `npm run build`（web/）を動かして、まとめてコミットする
- `tests/entrypoints/api/test_favicon.py` が、配った index.html が 3 つを指し、それぞれ正しい大きさの画像として返ることを確かめる
- 設計書は [design/ui.md](../design/ui.md) 8 節、スクリプトは [development/contributing.md](../development/contributing.md) 4 節

## 出典

- 本人の選択（2026-12-12、決定カードで案 T3）、Issue #413
- Evil Martians「How to Favicon」（よく使われるファビコンの最小の組の解説） https://evilmartians.com/chronicles/how-to-favicon-in-2021-six-files-that-fit-most-needs
