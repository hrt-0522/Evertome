# 移行の進み具合

この文書は、コードの構成の約束で、今を表す。構成を変えたら同じ PR で直す。書いてあることとコードが食い違っていたら、どちらかを直す。機能の設計は [design/](../design/overview.md)。

今のコードは、上の形へ移している途中です。PR を分けて進めます。

| PR | 中身 | 状態 |
| --- | --- | --- |
| 1（#8） | import-linter を入れ、今の層の向きを CI で検査する | 済み |
| 2（#9） | engine を workflow・adapters・application・common・entrypoints に分ける | 済み |
| 3a（#11） | book を移す：規則を domain に、ファイルの読み書きと書き出しを adapters/storage・adapters/rendering に、フェーズを application/phases に。中身は変えず、フェーズどうしの import をなくす | 済み |
| 3b（#12） | 保存と書き出しの差し込み：約束を domain/ports.py に置き、entrypoints/bootstrap.py の open_book が組み立てた BookServices を外から渡す（ノードには workflow の NodeContext.services から。2026-11-12 決定）。台帳・修正項目・仕上げの状態のクラスから規則を domain に取り出す | 済み |
| 3c（#13） | エージェントとの対話の差し込み：チャットと要件定義は domain/ports.py の AgentDialog（自前の DialogRequest）を通して動かし、ClaudeAgentOptions への組み替えは adapters/claude/dialog.py に置く。作り物の役には SimulatedRequest を渡す。外部のパッケージも見る契約を足す | 済み |
| 4a | 見回り（Supervisor）を application/supervisor.py に移す。プロセスの起動・生存の確認・コードの更新時刻は adapters/process（約束は LoopLauncher）に、本（Book）は domain/book.py に、本の一覧の約束は BookCatalog にする。entrypoints/bootstrap.py の make_supervisor で組み立てる | 済み（#18） |
| 4b | server を entrypoints/api のルーター（books・intake・finish・revisions・chat・ledger・runs）に分け、画面に返す形と手順（台帳の承認と取り込み、修正項目の追加と書き換えなど）を application の関数に移す。server/ をなくし、画面の API が adapters を直接使わないことも契約にする | 済み |
| 5 | ジャンルの設定（GenreProfile と genres/tech_book.toml）。books/ の形にバージョンを付ける | まだ |
| 6 | 更新のバッチ（参考文献の写しと確かめ直し、フィードバックの回収、entrypoints/batch.py） | まだ |
| 7（#502〜#507） | 基盤を第一の分け方にする（ADR 0091）：約束 2 を contracts に、観測を observability/ に立て、評価を evaluation/ に改名し、生成の domain・application・adapters を generation/ の中へ移す（上の 3a〜4b の場所は、今は generation/ の下） | 済み |

## 今のフォルダ

[folders.md](folders.md) の「今の形」にある。

## 移行中だけ認めている例外

- **tests は型を検査していない**：pyright（CI で動く。`[tool.pyright]` は pyproject.toml）は src だけを見る。adapters の実装が ports の約束を型まで満たすかは、entrypoints/bootstrap.py の open_book で組み立てるところで確かめる。tests は、テストの書き方による指摘（None を返しうる値をそのまま使う、偽物の型など）が多く、直しても得るものが少ないので外している（2026-11-15 決定）。
