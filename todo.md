# 残タスク

これからやること。終わったら消さずに `[x]` にする。
教科書の残タスクは `~/Private/Tech/Book/AI_Agent_System_Textbook/todo.md` にある。

## 機能

- [ ] 画面から本を削除できるようにする
  - [ ] 消し方を決める：本のフォルダごと消すか、ゴミ箱のフォルダに移して後から戻せるようにするか
  - [ ] ループが動いている本と、見回り（Supervisor）が起こそうとしている本は消せないようにする
  - [ ] API：`DELETE /api/books/{book_id}`（動いていれば 409）。処理は application のユースケースに置く（PR 4 のあとなら entrypoints/api のルーターから呼ぶ）
  - [ ] 画面：本の一覧に削除のボタンと、本の名前を入れさせる確認のダイアログを足す
  - [ ] テスト：消せること、動いている本は消せないこと、ほかの本に触れないこと、消したあと一覧から消えること

## アーキテクチャ

- [ ] アーキテクチャの移行を続ける（`docs/architecture.md` 3 節）
  - [ ] #14（画面とループの同時書き込みの修正）をマージする
  - [ ] `docs/architecture.md` の移行の表で、3c の行を「済み（#13）」に直す（今は「この PR」のまま）
  - [ ] pyright を CI に入れる（ports の Protocol と adapters の実装の型を確かめる。今はメソッドの名前だけをテストで見ている）
  - [ ] PR 4：`server/server.py`（529 行）を entrypoints/api のルーターに分け、処理を application のユースケースに移す。server が adapters/storage を直接使っているところ（Library・Book・progress_summary）をなくす
  - [ ] PR 5：ジャンルの設定（GenreProfile と `genres/tech_book.toml`）。books/ の形に版を付ける
  - [ ] PR 6：更新のバッチ（参考文献の写しと確かめ直し、フィードバックの回収、`entrypoints/batch.py`）
- [ ] 設計の見直し（2026-11-14）で見つけた弱いところを直す
  - [ ] BookServices（11 の口をまとめたもの）を、規則寄りの関数（検査・振り分け）には使う口だけを渡す形にする
  - [ ] ページの HTML を書き出す `application/site/pages.py`（499 行）を、書き出しの adapter に移すかを決める
  - [ ] ProgressRepository から、原稿の写しと差分を分ける
  - [ ] domain に残っている I/O（BookPaths の glob、図の古さを見る stat、時刻）を外に出すかを決める
