# 0022. ポートとアダプターの形に移し、層の向きを import-linter で CI が検査する

- 日付：2026-11-11
- 状態：採用（[0018](0018-one-repo-three-layers.md) の engine ← book ← server を、細かい層に分け直した。`src/evertome/` の直下に層を並べる部分は [0091](0091-platforms-first-layers-inside.md) で、基盤を第一の分け方にし中を層で分ける形に置き換えた）

## 状況

engine・book・server の 3 つのフォルダに分けていたが、保存・書き出し・Claude への接続が規則と混ざっていた。層の向きは約束だけで、破っても気づけなかった。

## 決定

- ポートとアダプター（ヘキサゴナル）の形にする：domain（規則と ports）、application（ユースケースとフェーズ）、workflow（グラフを動かす仕組み、旧 engine）、adapters（Claude・保存・書き出しなど）、entrypoints（画面の API・コマンド・常駐・組み立て）、common。
- 依存は外から内へだけ。import-linter の契約で CI が検査する（[#8](https://github.com/hrt-0522/textbook-creator/pull/8)）。
- 移行は PR を分けて進める（[#9](https://github.com/hrt-0522/textbook-creator/pull/9)〜[#19](https://github.com/hrt-0522/textbook-creator/pull/19)）。

## 理由

- 外部とのつながりを外に出せば、作り物の差し込みで試験でき、外の道具を替えても規則が変わらない。
- 約束を CI で検査すれば、破ったときにすぐ分かる。
- 名前は Cosmic Python（Architecture Patterns with Python）と AWS のヘキサゴナルの指針に合わせた。

## ほかの案

- 3 つのフォルダのまま：小さいうちは足りるが、保存や接続を替えにくい。
- 名前に kernel を使う案：Python ではほとんど使われないのでやめた（architecture.md 6 節）。

## 結果

- 型の検査（pyright、[#17](https://github.com/hrt-0522/textbook-creator/pull/17)）も同じ時期に CI に入れた。
- 分野の設定と更新のバッチの段は「まだ」（architecture.md 3 節）。

## 出典

- [#8](https://github.com/hrt-0522/textbook-creator/pull/8)
- [#9](https://github.com/hrt-0522/textbook-creator/pull/9)
- [#11](https://github.com/hrt-0522/textbook-creator/pull/11)
- [#12](https://github.com/hrt-0522/textbook-creator/pull/12)
- [#13](https://github.com/hrt-0522/textbook-creator/pull/13)
- [#18](https://github.com/hrt-0522/textbook-creator/pull/18)
- [#19](https://github.com/hrt-0522/textbook-creator/pull/19)
- docs/architecture.md 2・3・6 節
