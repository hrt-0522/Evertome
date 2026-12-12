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

## 今のフォルダ

```text
src/textbook_creator/
├── domain/         layout.py（本のフォルダの置き場所）・design.py・book.py（本と章の進み具合）・
│                   publishing.py（公開の規則：公開用の名前・ブランチ・URL）・versioning.py（バージョンの記録の規則。#86）・
│                   agent_login.py（アプリ専用のログインの状態と、切れる時期の目安）・
│                   ledger.py・revisions.py・triage.py・ports.py（保存・書き出し・対話・本の一覧・
│                   ループのプロセスの約束）
├── workflow/       グラフを止まらずに動かし、記録を残す（旧 engine）
├── application/    phases/（requirements・plan・write・finish・revise）・chat/・site/・app.py・
│                   supervisor.py（ループの見回り）・loops.py・services.py（差し込むものの一式）・records.py（台帳・修正項目・仕上げの
│                   状態の操作）・books.py・checks.py・ledger.py・revisions.py・assets.py・
│                   agents.py・prompts.py・reports.py・retries.py・dialog.py・models.py・
│                   publishing.py（本のサイトの公開の手順。#74）・versioning.py（区切りで本のバージョンを記録する。#86）
│                   new_book.py（本を作り、公開用の名前と控えのリポジトリまで用意する。#100）・
│                   book_ids.py（題から作ったフォルダ名を英語の ID に移す。#207）
├── adapters/       claude/（Agent SDK のセッション・フック・アプリ専用のログイン）・storage/（状態のファイル・本の一覧）・rendering/（Tailwind・Playwright・
│                   テーマ）・process/（ループのプロセスを起こす）・fake/（作り物のセッションと
│                   書き出し）・notify/・publish/（本のサイトを公開用リポジトリに git で置く。#74）・
│                   documents/（人が渡した文書を読める形にする：PDF の文字起こし。#71）・
                  versioning/（本のバージョンを本のフォルダの git で記録し、控えに送る。#86。
                  控えのリポジトリを gh で作る。#100）
├── delivery/       配布の基盤（domain・application・adapters。生成を知らない。ADR 0047・design/delivery.md）
├── evaluations/    評価の基盤（domain・application・adapters。生成と配布を知らない。ADR 0038）
├── contracts/      基盤どうしの約束の型（標準ライブラリと Pydantic だけ。solution-strategy.md の約束 1〜5）
├── manual/         アプリに同梱する使い方
├── common/         files.py
└── entrypoints/    api/（画面のサーバー：app.py・deps.py・jobs.py・security.py・routers/・static/）・
                    cli.py・launchd.py・bootstrap.py（open_book：本 1 冊ぶんの置き場・書き出し・対話の口、
                    make_supervisor：見回りを組み立てる）
```

## 移行中だけ認めている例外

- **tests は型を検査していない**：pyright（CI で動く。`[tool.pyright]` は pyproject.toml）は src だけを見る。adapters の実装が ports の約束を型まで満たすかは、entrypoints/bootstrap.py の open_book で組み立てるところで確かめる。tests は、テストの書き方による指摘（None を返しうる値をそのまま使う、偽物の型など）が多く、直しても得るものが少ないので外している（2026-11-15 決定）。
