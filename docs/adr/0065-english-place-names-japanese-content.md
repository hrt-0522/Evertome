# 0065. 画面の場所の名前は IT で定番の英語にし、中身は日本語のままにする

- 日付：2026-12-12
- 状態：採用（#393）。本の中の区切り（Build・Review・Deliver）は [0095](0095-console-shell-by-platform.md) で基盤の名前に置き換えた

## 状況

画面の左の案内・タブ・パンくずは、すべて日本語にしていた（「つくる」「確かめて直す」「届ける」「決めごと台帳」など）。本人（2026-12-12）は、メイン画面は日本語ベースでよいが、左のペインなどは IT 業界の標準に合わせた方が分かりやすい、「届ける」のような言葉を無理に日本語にしなくてよい、GitHub の UI を参考に、と言った。GitHub の画面は日本語に訳されておらず、日本の開発者も Pull requests・Actions・Releases・Settings をそのまま読んでいる。AWS のコンソールの日本語版も、サービスの名前は英語のまま残している。一方で、無理に訳した案内の言葉は、ほかの道具で覚えた名前と結びつかず、どこに何があるかを毎回読み直させる。

## 決定

1. **場所の名前**（左の案内の項目と区切り、ページの上のタブ、パンくず、ページの題、左の下の操作）は英語にする。IT で定番の言葉があれば、それを使う（GitHub・GitLab・AWS の言葉）
2. **中身**（説明文、表の見出し、ボタンの操作、確かめの欄、空のときの文、「あなたの番」などの状態）は日本語のまま。ボタンは操作なので、「公開」「仕上げを始める」のように日本語に残す（Start・Stop は今のまま）
3. ページの題はメニューと同じ名前にする今の決まり（[design/ui.md](../design/ui.md) 5 節）を守る。題は英語、その下の説明は日本語
4. 本文の中でページを指すとき（「Revisions のページで直します」）は、メニューの英語の名前を「」で囲んで使う。概念の名前（修正項目・決めごと台帳・関門）は本文では日本語のまま
5. 名前は `web/src/lib/router.ts` の定数（`SECTION_LABELS`・`TAB_LABELS`・`CHAPTER_TAB_LABELS`・`NAV_GROUP_LABELS`・`SHELL_LABELS`）にだけ書き、案内・タブ・パンくず・題はそこから読む。英語版（#394）で言語ごとのファイルに移す
6. チャット欄の役には、ページを英語の名前と日本語の説明で渡す（`application/chat/context.py` の `PAGE_LABELS`）。人が画面の名前で聞いても答えられるように

| 今 | 新しい名前 |
| --- | --- |
| 本の一覧・状態・トレース・設定 | Books・Status・Traces・Settings |
| すべての本・概要 | All books・Overview |
| つくる・確かめて直す・届ける（区切り） | Build・Review・Deliver |
| 要件定義・設計書・章・実行 | Requirements・Design docs・Chapters・Runs |
| 仕上げ・修正・決めごと台帳・参照したリンク | Polish・Revisions・Decisions・Visited links |
| 成果物・公開・変更の記録 | Artifacts・Releases・Changelog |
| 本の設定 | Settings（GitHub のリポジトリの Settings と同じく、本の中の設定） |
| 実行のタブ：概要・トレース・メトリクス・役とスキル・本の状態 | Overview・Trace・Metrics・Agents・State |
| 章のタブ：原稿・試行と判定・修正項目 | Draft・Attempts・Revisions |
| チャット・ログアウト・たたむ・メニュー | Chat・Sign out・Collapse・Menu |

## 理由

- 案内は「場所を探す」ための言葉で、読む人はほかの道具で覚えた名前を手がかりにする（Nielsen の 10 の原則の 4「一貫性と標準」）。中身は「読んで判断する」ための言葉で、母語の方が速く正確に読める。役目で分けると、どこを英語にするかの線が引ける
- 区切りは GitLab の左の案内（Plan・Build・Deploy・Operate）と同じく動詞にした。「届ける」は配布の基盤（[0047](0047-split-delivery-platform.md)、delivery）と同じ Deliver
- 「公開」は GitHub の Releases に合わせた（バージョンを上げ・戻す場所）。「変更の記録」は記録ごとの差分なので Changelog
- 名前を 1 か所に集めると、英語版を作るときに言語ごとのファイルへ移すだけで済む

## ほかの案

- 全部を英語にする：本文や確かめの欄まで英語にすると、判断の速さと正確さが落ちる。本人もメイン画面は日本語と言っている
- 英語と日本語を並べる（「Revisions 修正」）：案内の幅を取り、たたんだときの名前も長くなる。英語の名前で迷う人のために、チャット欄と使い方に日本語の説明を置く
- 仕上げを Copyedit にする：出版の言葉としては正しいが、IT の道具の利用者にはなじみがない。Polish の方が「通して読みそろえる」に近い

## 結果

- 章のタブの Revisions と、本の中の Revisions が同じ名前になる。どちらも修正項目で、章のタブはその章の分だけ。同じものを同じ名前で呼ぶので分けない
- 設計書は [design/ui.md](../design/ui.md) 2 節・5 節。使い方（manual）は 2 節とページを指すところ
- 英語版（多言語化）は #394

## 出典

- 本人の要望（2026-12-12）、Issue #393
- Nielsen Norman Group「10 Usability Heuristics for User Interface Design」 https://www.nngroup.com/articles/ten-usability-heuristics/
- GitLab Pajamas「Navigation sidebar」 https://design.gitlab.com/usability/navigation-sidebar
