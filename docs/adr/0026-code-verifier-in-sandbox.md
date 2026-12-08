# 0026. コード例はサンドボックスで動かして確かめる（コードの検証役）

- 日付：2026-11-21
- 状態：採用（本ごとの切り替え。既定は切）

## 状況

技術書のコード例は、検査役が読むだけで、実際に動くかは確かめていなかった（推測：導入の理由として Issue に明記はない）。

## 決定

- 実行フェーズの章の周に、コードの検証役を入れる。
- 検証役は Bash を Claude Code のサンドボックス（macOS は Seatbelt）の中だけで使う。通信はパッケージの置き場だけ。書けるのは `verify/` だけ。
- API キーは使わせない。有料の API やクラウドの SDK は作り物に差し替える。見るのはコードが動くか、使い方が正しいか。
- 関門は、章のすべてのコードに実行の記録があり、終了コードが 0 であること。

## 理由

- 動かして確かめるのがいちばん確か。
- サンドボックスに閉じ込めれば、エージェントにコマンドを使わせても手元を壊さない。

## ほかの案

- 読むだけの検査を続ける：動かない例が残りうる（推測）。

## 結果

- 12-01 に、検証が切の本で書き手が出力例を伏せ字（`x.xxx` など）で埋めて合格したことが分かった。伏せ字を不合格にし、検証役の出力から値を書き写す形にした（[#92](https://github.com/hrt-0522/textbook-creator/pull/92)・[#93](https://github.com/hrt-0522/textbook-creator/pull/93)）。
- 12-06 に、時間の揺れや通信の中継の切断で章を落とさないようにした（[#99](https://github.com/hrt-0522/textbook-creator/pull/99)）。

## 出典

- [#68](https://github.com/hrt-0522/textbook-creator/issues/68) / [#69](https://github.com/hrt-0522/textbook-creator/pull/69) / [#70](https://github.com/hrt-0522/textbook-creator/pull/70)
- [#91](https://github.com/hrt-0522/textbook-creator/issues/91) / [#92](https://github.com/hrt-0522/textbook-creator/pull/92) / [#93](https://github.com/hrt-0522/textbook-creator/pull/93) / [#99](https://github.com/hrt-0522/textbook-creator/pull/99)
- docs/design.md 13.1 節
