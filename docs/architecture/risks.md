# リスクと技術的負債

分かっている問題と、わざと借りているもの（技術的負債）です。各行は、返す・手当てする Issue か、「受け入れる（理由）」を持ちます。Issue が閉じたら、その行を消すか、残るものだけに書き直します。

起きやすさと影響は「高・中・低」の 3 段です。影響は「本の品質と正確さ」「本づくりが止まる」「失う」を重く見ます。

## 1. リスク

| # | リスク | 起きやすさ | 影響 | 手当て | Issue |
| --- | --- | --- | --- | --- | --- |
| R1 | サブスクのログインでの使い方が、利用条件の「ふつうの個人の使い方」を外れるとみなされる。条件そのものが変わる | 中 | 高（本づくりが止まる） | 本番の本はサブスクのまま個人で使う（[ADR 0009](../adr/0009-personal-use-subscription.md)）。実験は API キーで分ける。配るバージョンは各自の API キー（[ADR 0031](../adr/0031-separate-app-login.md)） | [#214](https://github.com/hrt-0522/textbook-creator/issues/214) |
| R2 | 利用枠が尽きて、本づくりが何時間も止まる | 高 | 中 | 戻る時刻まで待って自動で再開する（[design/never-stop.md](../design/never-stop.md)）。モデルは下げない | 受け入れる（待てば戻り、品質を下げるよりよい） |
| R3 | モデルの更新や廃止で、書きぶりや検査役の厳しさが黙って変わる | 中 | 高（品質） | 役ごとにモデルを決めて記録する（[ADR 0016](../adr/0016-model-per-role.md)）。設定のバージョンを持ち、外からの採点で前と比べる（[design/evaluation.md](../design/evaluation.md)） | まだ Issue なし：評価の移り方（design/evaluation.md）の段で起票する |
| R4 | 誤った内容や古い出典が、関門を通って本に入る | 中 | 高（品質と正確さ） | 検査役と関門、出典の確かめ、決めごと台帳、人の確認（仕上げ・修正）。出版後の確かめ直しは更新のバッチで | [#134](https://github.com/hrt-0522/textbook-creator/issues/134) |
| R5 | 全部が 1 台の Mac にあり、壊れる・失くすと本もサーバーも止まる | 低 | 高（失う） | 本ごとの git と非公開 GitHub の控え（[ADR 0030](../adr/0030-per-book-git-history.md)）。控えのない本が残っている | [#123](https://github.com/hrt-0522/textbook-creator/issues/123) |
| R6 | 検証役が動かすコードが、閉じ込めを抜けて手元のファイルを壊す・外へ送る | 低 | 高 | Claude Code の閉じ込め（Mac は Seatbelt。[ADR 0026](../adr/0026-code-verifier-in-sandbox.md)）。脅威の洗い出しはセキュリティの設計で | [#192](https://github.com/hrt-0522/textbook-creator/issues/192) |
| R7 | 画面を外から開いたとき、HTML に埋めたトークンが盗まれ、利用枠を使う操作をされる | 低（Tailscale の中だけ） | 中 | 127.0.0.1 と Tailscale だけで開く。送り元の確認。入口ごとの鍵に替える | [#151](https://github.com/hrt-0522/textbook-creator/issues/151) |
| R8 | 公開した本のページに、ほかのサイトのスクリプトを差し込まれる | 低 | 中 | 本は自分で書き出した静的な HTML だけ。Content-Security-Policy を足すかを決める | [#122](https://github.com/hrt-0522/textbook-creator/issues/122) |
| R9 | OpenTelemetry の生成 AI の規約（「開発中」）の名前が変わり、過去の記録とつながらなくなる | 中 | 低 | 名前の一覧にバージョンを付け、変わったら読み替える（[design/observability.md](../design/observability.md)） | 受け入れる（標準に乗る利点の方が大きく、読み替えで済む） |

## 2. 技術的負債

| # | 借りているもの | なぜ借りたか | いつ返すか | Issue |
| --- | --- | --- | --- | --- |
| D1 | API に型の付いていない操作がある（api/spectral.json の overrides） | 画面を先に動かすため | 入口を増やす前（API v1 を固めるまで） | [#144](https://github.com/hrt-0522/textbook-creator/issues/144)〜[#148](https://github.com/hrt-0522/textbook-creator/issues/148) |
| D2 | 長い処理が「仕事（job）」の資源にそろいきっていない（要件定義の 3 つだけ。動く場所も API のプロセスの中） | 処理ごとに作ってきたため | 同上 | [#269](https://github.com/hrt-0522/textbook-creator/issues/269)・[#270](https://github.com/hrt-0522/textbook-creator/issues/270) |
| D3 | 変化のイベントの元が、本のフォルダを 1 秒ごとに見回る仕組み（書いた側が知らせを出すのではない。サーバーを何台にも増やすと、台ごとに番号がずれる） | ループが別のプロセスでファイルに書くため、置き場を見るのがいちばん少ない変更だった（#150） | ワーカーを分けるとき | [#270](https://github.com/hrt-0522/textbook-creator/issues/270) |
| D4 | 記録が自前の spans.jsonl だけで、メトリクスを画面を開くたびに全部読んで集計する | 1 冊ずつ見るなら足りたため | 観測の段（[design/observability.md](../design/observability.md) の移り方） | まだ Issue なし：観測の移り方の段で起票する |
| D5 | 分野の設定がなく、技術書の決めごとが共通の仕組みに混ざっている | 最初の分野を先に通すため | 評価の物差しを作る前後 | [#133](https://github.com/hrt-0522/textbook-creator/issues/133) |
| D6 | domain に I/O（BookPaths の glob・図の stat・時刻）が残っている | 移行の途中のため | 層をそろえる作業で | [#138](https://github.com/hrt-0522/textbook-creator/issues/138) |
| D7 | ProgressRepository が原稿の写しと差分も持つ | 同上 | 同上 | [#137](https://github.com/hrt-0522/textbook-creator/issues/137) |
| D8 | ページの HTML を書き出す application/site/pages.py の置き場 | 同上 | 同上 | [#136](https://github.com/hrt-0522/textbook-creator/issues/136) |
| D9 | BookServices を規則寄りの関数にもまるごと渡している | 同上 | 同上 | [#135](https://github.com/hrt-0522/textbook-creator/issues/135) |
| D10 | launchd の設定のログの名前を内側で決めている | 同上 | 同上 | [#131](https://github.com/hrt-0522/textbook-creator/issues/131) |
| D11 | 設計の文書に経緯が混ざっている | 文書の決まりより前に書いたため | 文書をそろえる作業で | [#141](https://github.com/hrt-0522/textbook-creator/issues/141) |
| D12 | Mac 専用の部品（launchd・osascript・gh のログイン・秘密のファイル） | Mac 1 台で使うため | どこでも動く形の段（[ロードマップ 5.1 節](../product/roadmap/2026-12-08.md)） | まだ Issue なし：その段で起票する |
| D13 | 検証役の作業場所（verify/）が本のバージョンの記録に入る | 記録を作ったときに除き忘れた | すぐ | [#201](https://github.com/hrt-0522/textbook-creator/issues/201) |
| D14 | 大文字と小文字だけが違う英語の名前に、本を移せない（Mac） | Mac のファイルシステムが大文字と小文字を区別しない | すぐ | [#217](https://github.com/hrt-0522/textbook-creator/issues/217) |
| D15 | 画面（web/）に部品の単体テストがない | 画面の中に計算が少なく、画面のテストで足りているため | 画面の中の計算が増えたとき（[development/testing.md](../development/testing.md) の未決） | 受け入れる（今は型と画面のテストで足りる） |
| D16 | 型の検査（pyright）が tests/ を見ない | 指摘の多くがテストの書き方で、直しても得るものが少ないため | 返さない | 受け入れる（src は検査しており、テストは動かして確かめている） |

## 3. 未決

- R3・D4・D12 の Issue：観測・評価・どこでも動く形の段を Issue に分けるときに起票する（推奨：観測と評価の設計が固まった時点で、移り方の段ごとに 1 本ずつ）
