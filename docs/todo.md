# 残タスク

これからやること（大きな粒）。手をつけるときに GitHub の Issue を作り、項目に番号を添える。細かい手順と経過は Issue に書く（docs/contributing.md 0.1 節）。終わったら消さずに `[x]` にする。
教科書の残タスクは `~/Private/Tech/Book/AI_Agent_System_Textbook/todo.md` にある。

## 機能

- [x] 仕上げのあとは人に返さず、修正のフェーズで直し続ける（#41）
  - [x] ① 計画・実行・仕上げを止めずに続ける。「完成にする」「章を実行に戻す」をなくす
  - [x] ② 修正の項目に「章を書き直す」を足す（修正のフェーズから章の試行を呼び、その章だけ書き直す）
    - [x] 項目の種類と、修正のグラフから章の試行を呼ぶところ
    - [x] 画面（修正項目を足す欄）と manual.md
- [x] 本のサイトを Cloudflare Pages で公開する（公開用リポジトリに push。テスト公開と公開のボタン）（#74）
  - [ ] Cloudflare Pages のプロジェクトを作り、3 冊をテスト公開して確かめる
  - [ ] 本のページが読み込むものを確かめてから、Content-Security-Policy を `_headers` に足すかを決める
- [ ] 修正のページの見せ方を考える（項目の並べ方・まとめて採用・意図の要る項目を問いと選択肢にする）
- [ ] 要件書を変えたときの扱いを決める（一部だけの変更は修正の項目にし、本全体の変更だけ計画からやり直す案）
- [ ] 人が読む使い方の HTML（docs/site/manual/）を作る
  - [ ] 画面が落ち着いてから作る。写真を使い、よくやることから順に並べる。全部の部品を書かなくてよい
  - [ ] docs/manual.md（チャット欄のエージェントが読む、文字だけで全部を書いたもの）とは別に書く。中身がずれてもよい
  - [ ] 作ったら docs/images/manual/ の写真を使うか作り直すか決め、使わないものは消す
- [x] 画面から本を削除できるようにする（#29）
  - [x] 消し方を決める：books/.trash/ に移して、後から戻せるようにする
  - [x] ループが動いている本と、見回り（Supervisor）が起こそうとしている本は消せないようにする
  - [x] API：`DELETE /api/books/{book_id}`（動いていれば 409）。処理は application のユースケースに置く（entrypoints/api/routers/books.py から呼ぶ）
  - [x] 画面：本の一覧に削除のボタンと、本のフォルダ名を入れさせる確認のダイアログを足す
  - [x] テスト：消せること、動いている本は消せないこと、ほかの本に触れないこと、消したあと一覧から消えること

## 本物のエージェントで動かして確かめる

2026-11-08〜12 に、本物のエージェントで一通り動かした（どれも 11/15 のリファクタリングより前のコード）。

- [x] 実行フェーズ：DevOps で 22 章（合格 20・要確認 2。ch18 は役割の取り決め違反、ch22 は出典の検査で誤り 1 件）
- [x] 仕上げ：両方の本。AIエージェントシステムの教科書は完成にした。DevOps は報告があなたの判断待ち（判断する指摘 22 件）
- [x] 修正：AIエージェントシステムの教科書で 6 回（304 項目：直した 108・見送り 196）。出典のキーの食い違い 18 件は全部直した。付録 B・C・D は 3 件直し、1 件見送り
- [x] チャット欄：両方の本で少し使った
- [x] 今のコードで本物を通す：DevOps の ch18 を書き直し（2 回目の試行で合格）、修正のフェーズを動かした（2026-11-18）
- [x] ch18 の 1 回目の試行が、前の実行と同じく「役割の取り決め違反」で無効になった原因を調べた：人が画面で書き換えたファイル（book.json）を違反と見なしていた（#43）
- [ ] チャット欄が、書き直した manual.md をもとに正しく答えるかを見る
- [ ] 実行フェーズの結果（要確認になった 2 章の理由）を見て、指示・上限・検査の厳しさを直すかを決める

## 機能（handoff.md から移した）

- [ ] PDF（同じ HTML を Chromium で印刷。組版が足りなければ Vivliostyle）と、索引
- [ ] 読者のフィードバックの受け取り口（Google Apps Script。design.md 15.6）
- [ ] 設計書の構成の直しが部の中身に関係ないときは、部の細分化をやり直さない（今は全部やり直している）
- [ ] entrypoints/launchd.py の launchd の設定で、ログの名前が server.out に決め打ちなのを、使う側から渡す形にする
- [ ] 最初の 1 章（見本の章）だけ本人が見て OK を出すかを決める

## 不具合

- [x] books/ の直下にファイル（Finder が作る `.DS_Store` など）があると、本の一覧（`Library.books()`）が NotADirectoryError で落ちる（2026-11-15 に再現。`read_json` が FileNotFoundError しか受けないため）
  - [x] 影響：サーバーの起動（lifespan で本を一覧する）が失敗する。起動したあとに置かれた場合は、`GET /api/books` が 500 になり、見回り（`Supervisor.run_forever`）は本ごとの try の外で落ちて止まる
  - [x] 直し方：`Library.books()` でフォルダだけを読む。テスト（`tests/adapters/storage/test_library.py`）にファイルがある場合を足す

## アーキテクチャ

- [ ] アーキテクチャの移行を続ける（`docs/architecture.md` 3 節）
  - [x] #14（画面とループの同時書き込みの修正）をマージする
  - [x] `docs/architecture.md` の移行の表で、3c の行を「済み（#13）」に直す（今は「この PR」のまま）
  - [x] pyright を CI に入れる（ports の Protocol と adapters の実装の型を確かめる。今はメソッドの名前だけをテストで見ている）
  - [x] PR 4：`server/server.py`（529 行）を entrypoints/api のルーターに分け、処理を application のユースケースに移す。server が adapters/storage を直接使っているところ（Library・Book・progress_summary）をなくす
    - [x] 4a：見回り（Supervisor）を application に移し、プロセスの起動を adapters/process（LoopLauncher）に、Book を domain に出す
    - [x] 4b：server を entrypoints/api のルーターに分け、server/ をなくす
  - [ ] PR 5：ジャンルの設定（GenreProfile と `genres/tech_book.toml`）。books/ の形に版を付ける
  - [ ] PR 6：更新のバッチ（参考文献の写しと確かめ直し、フィードバックの回収、`entrypoints/batch.py`）
- [ ] 設計の見直し（2026-11-14）で見つけた弱いところを直す
  - [ ] BookServices（11 の口をまとめたもの）を、規則寄りの関数（検査・振り分け）には使う口だけを渡す形にする
  - [ ] ページの HTML を書き出す `application/site/pages.py`（499 行）を、書き出しの adapter に移すかを決める
  - [ ] ProgressRepository から、原稿の写しと差分を分ける
  - [ ] domain に残っている I/O（BookPaths の glob、図の古さを見る stat、時刻）を外に出すかを決める
