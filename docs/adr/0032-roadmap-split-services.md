# 0032. 長期の計画：生成・観測・評価を、EC2 へ移す前に別のサービスとして切り出す

- 日付：2026-12-08
- 状態：採用（順番は PR 110 で直している途中。「別のサービスとして切り出す」の進め方は [0037](0037-otlp-and-contracts-first.md) で補った）

## 状況

道具は Mac の常駐で動いている。EC2 で動かす、評価や観測を強くする、独自のハーネスや推論の基盤を試す、といった先の話が散らばっていた。

## 決定

- 長期の計画（12 段階）を docs/roadmap.md に書く。
- 生成・観測・評価を、EC2 へ移す前に別のサービスとして切り出す。順番は 観測（OTel の SDK と OTLP）→ 本をまたいだ分析 → 評価 → 分野の設定 → どこでも動く形と EC2。
- 設計はエンタープライズの規模を前提に考える。

## 理由

- この道具は設計を学ぶ場でもある。自分用だからで片づけず、規模が大きくなったときの形を基準にする（本人の方針、12-08）。
- 先にサービスの境目を決めてから移すほうが、移すときの変更が小さい（推測）。

## ほかの案

- EC2 へ先に移す：最初の順番の案だったが、本人が 12-08 に変えた。

## 結果

- 外から画面を開くのは Tailscale、トークンは AWS の Parameter Store、Mac 専用の部品は Mac と Linux の両方で動く形に、通知の仕組みは要らない、と 12-07 に決めた。
- 本番と実験の分け方、EC2 を急ぐ理由と予算、MCP の使い道、GPU の場所はまだ決めていない。

## 出典

- [#103](https://github.com/hrt-0522/textbook-creator/issues/103) / [#104](https://github.com/hrt-0522/textbook-creator/pull/104)
- [#107](https://github.com/hrt-0522/textbook-creator/issues/107) / [#108](https://github.com/hrt-0522/textbook-creator/pull/108)
- [#109](https://github.com/hrt-0522/textbook-creator/issues/109) / PR 110（2026-12-08 時点で未マージ）
- docs/product/roadmap/2026-12-08.md（2026-12-08 に docs/roadmap.md から移した）
