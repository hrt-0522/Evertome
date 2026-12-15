# 層をまたぐ約束

この文書は、コードの構成の約束で、今を表す。構成を変えたら同じ PR で直す。書いてあることとコードが食い違っていたら、どちらかを直す。機能の設計は [design/](../design/overview.md)。

- **保存**：状態のファイルは「一時ファイルに書いてから置き換える」（common/files.py）。途中でプロセスが落ちても壊れたファイルを残さない。一時ファイルの名前は書くたびに変える（同じ名前だと、2 つのプロセスが同時に書いたときに中身が混ざる）。
- **同時に書き換える**：画面のサーバーとループは別のプロセスで、同じ本の状態のファイルを書き換える（サーバーの中でも、同時に来た要求は別のスレッドで動く）。台帳・修正項目・仕上げの状態を「読む → 変える → 書く」ときは、generation/application/records.py の Ledger・Revisions・Finishing を通し、本ごとのロック（generation/domain/ports.py の StateLock、実装は common/file_lock.py の fcntl.flock。配布の公開用リポジトリの写しも同じロックを使う。BookServices.lock）で囲む。実行のノードが進み具合（progress.json）を書くときも、同じロックで囲む。読んで判断してから書く手順（台帳の振り分け、機械の検査の取り込み）は、`locked()` で手順全体を囲む（ロックは入れ子にできる）。時間のかかる処理（ページの書き出しなど）はロックの外で行う。tests/generation/application/test_concurrent_writes.py が 2 つのプロセスで確かめ、tests/generation/application/test_records.py が「書く所はどれもロックの中」を見張る。
  - 囲んでいないもの：要件定義とチャットの会話（画面のサーバーだけが書く）。
  - fcntl を使うので、macOS と Linux だけで動く。
- **実行の記録**：runs/ は workflow が書き、画面は読むだけ（実行の状態は workflow/runtime/reader.py、スパンの記録と集計は観測の基盤 observability/。#503）。runs/ には関数の名前（`__qualname__`）だけを残し、モジュールのパスは残さない。なので、ファイルを移しても保存済みの実行は続きから動く。
- **進み具合を書き換えるのはコードだけ**：エージェントには書かせない（「終わった」と自己申告で書き換えられないようにする）。
- **テスト**：tests/ は src と同じ分け方にする。外部につながらずに動かせるよう、adapters は偽物に取り替える。
