# 0043. 道具のライセンスを MIT にする

- 日付：2026-12-10
- 状態：採用

## 状況

道具そのもののライセンスを決めていなかった（pyproject.toml にも書いていない）。配れる水準を目指すには、使ってよい条件を示す必要がある。使っている部品は、間接の依存を含めて MIT・BSD・Apache-2.0・ISC・PSF と certifi の MPL-2.0 だけで、どのライセンスも選べる（[development/dependencies.md](../development/dependencies.md)）。

## 決定

道具を MIT ライセンスにする。リポジトリの直下に LICENSE を置き、pyproject.toml と web/package.json にも書く。

## 理由

- いちばん短く、広く知られていて、使う側の手間が少ない。
- 依存のライセンスとぶつからない。

## ほかの案

- Apache-2.0：特許の扱いがはっきりするが、文が長く、変えたことの表示などの手間が増える。個人の道具では利点が小さい。

## 結果

- 道具で作った本（books/ の中身）は、このライセンスに含まれない。本の扱いは本ごとに決める。
- Claude Code 本体など、同梱・利用する外のものはそれぞれの条件に従う（dependencies.md の 4 節）。

## 出典

- [#272](https://github.com/hrt-0522/textbook-creator/issues/272)
- 2026-12-10 の本人の決定
