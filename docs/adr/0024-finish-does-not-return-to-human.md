# 0024. 仕上げを人に返さず、計画から修正まで止めずに続ける

- 日付：2026-11-18
- 状態：採用（[0012](0012-human-check-in-finish.md) を置き換えた）

## 状況

仕上げのあと「あなたの確認待ち」で止まり、人が「完成にする」か「章を実行に戻す」を選ぶ形だった（[0012](0012-human-check-in-finish.md)）。戻すボタンが分かりにくく（[#40](https://github.com/hrt-0522/textbook-creator/issues/40)）、人が見るまで本がそこで止まっていた。

## 決定

- 要件定義のあと、計画 → 実行 → 仕上げ → 修正 まで、ループは止まらずに続けて動く。
- 仕上げは人に返さない。判断の要る指摘は修正項目にして並べるだけ。
- 「完成」という区切りは作らず、修正のフェーズでずっと直し続ける。
- 章の書き直しは、修正項目の 1 種類（章を書き直す）にする。

## 理由

- 本は完成せず、直し続けるもの（本人の考え）。それなら完成の区切りで止める理由がない。
- 人を待つ場所を減らせば、[0001](0001-human-on-the-loop.md) と [0015](0015-never-stop-the-loop.md) の形に戻る。

## ほかの案

- 仕上げの確認を残し、画面だけ分かりやすくする（[#40](https://github.com/hrt-0522/textbook-creator/issues/40) の直し方）：止まる場所は残る。

## 結果

- これで人が関わるのは、最初の要件定義と、修正のフェーズで本当に人が要るものだけになった。どれが本当に要るかは [0025](0025-return-only-what-needs-a-human.md) で決めた。

## 出典

- [#41](https://github.com/hrt-0522/textbook-creator/issues/41) / [#42](https://github.com/hrt-0522/textbook-creator/pull/42) / [#45](https://github.com/hrt-0522/textbook-creator/pull/45) / [#46](https://github.com/hrt-0522/textbook-creator/pull/46)
- docs/design.md 12・16 節
