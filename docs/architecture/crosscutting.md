# 横断の考え方

この文書は、道具のあちこちに効く考え方を 1 枚で一覧する（arc42 8 節）。テーマごとに、今の決まりを短く書き、詳しい文書と ADR にリンクする。中身はリンク先が正本で、ここには写さない。決まりを変える PR で一緒に直す。今あるものと、決めていてまだ作っていないもの（「これから」と書く）を分けて書く。

## 一覧

| テーマ | 今の決まり（短く） | 詳しく |
| --- | --- | --- |
| 止めない | ループを止めてよいのは本人の Stop と、設計で決めた人の確認だけ。利用枠は戻る時刻まで待ち、落ちたら起こし直し、上限まで不合格の章は脇に置く | [design/never-stop.md](../design/never-stop.md)、[ADR 0015](../adr/0015-never-stop-the-loop.md) |
| 誤りの扱い | 下の「誤りの種類」の表 | [design/never-stop.md](../design/never-stop.md)、[design/api.md](../design/api.md) 2 節 |
| モデルの選び方 | 役ごとにモデルを決め（品質を決める判断は Opus）、バージョンを固定した名前で書く。利用枠が足りなくても自動で下げない | [design/models.md](../design/models.md)、[ADR 0003](../adr/0003-quality-first-no-model-downgrade.md)・[0016](../adr/0016-model-per-role.md) |
| エージェントとプログラムの線引き | 推論が要る仕事だけをエージェントに。合否・次に動かすもの・進み具合はプログラム。エージェントの出力は構造化した形で受け、プログラムで確かめる | [solution-strategy.md](solution-strategy.md)、[ADR 0014](../adr/0014-deterministic-in-code.md) |
| 人との関わり | 人はループの外から、判断が要るものだけに関わる。人に返すものは「あなたの確認待ち」にまとめる | [design/human-interaction.md](../design/human-interaction.md)、[ADR 0001](../adr/0001-human-on-the-loop.md)・[0025](../adr/0025-return-only-what-needs-a-human.md) |
| ログインと秘密 | エージェントはアプリ専用の設定の置き場所と、サブスクリプションの長期トークンで動く。トークンはアプリのフォルダ（0700）の `login.json`（0600）。`ANTHROPIC_API_KEY` は空にして渡す。実験だけは API キーを使う（これから） | [ADR 0031](../adr/0031-separate-app-login.md)、[ADR 0040](../adr/0040-separate-experiments-with-api-key.md)、[context.md](context.md) |
| 入口の守り | 画面は `127.0.0.1` だけで待ち受け、送り元（Origin）・名前（Host）・起動ごとのトークンを確かめる。これから：入口ごとの鍵と範囲（read・operate・admin）、操作の記録 | `entrypoints/api/security.py`、[design/api.md](../design/api.md) 5 節、[ADR 0034](../adr/0034-one-typed-api-for-all-entrypoints.md) |
| 閉じ込め | エージェントが使える道具は役ごとに決める。コード例を動かす検証役は Claude Code の閉じ込めの中で、通信先を決めたものだけにし、閉じ込めが使えなければ動かさない | [ADR 0026](../adr/0026-code-verifier-in-sandbox.md)、`application/agents.py` |
| エージェントが読めるもの | アプリのエージェントは本のフォルダと同梱の使い方だけを読む。開発用の文書やリポジトリは読ませない | [ADR 0033](../adr/0033-bundle-manual-separate-from-dev-docs.md) |
| 書き込みと同時の書き換え | 状態のファイルは一時ファイルに書いてから置き換える。画面のサーバーとループが同じ本を書き換えるところは、本ごとのロックで囲む。進み具合を書くのはコードだけ | [contracts.md](contracts.md) |
| 記録と観測 | すべての役・道具の呼び出し・待ちをトレースに残し、生ログは消さない。名前は OpenTelemetry の規約に合わせる。これから：OTLP で Collector に集め、メトリクスを記録する | [design/observability.md](../design/observability.md)、[ADR 0037](../adr/0037-otlp-and-contracts-first.md) |
| 評価 | 章を通すかは生成の中の関門（検査役と合否の関数）が決める。道具が良くなったかは、これから評価の基盤が外から採点する。どちらも同じ形の評価の記録にする | [design/evaluation.md](../design/evaluation.md)、[ADR 0038](../adr/0038-split-gate-and-external-grading.md) |
| バージョン | 本は区切りごとに本ごとの git で記録し、要件書と設計書は確定ごとに番号を持つ。これから：記録に本・設定・道具のバージョンの印を付ける | [design/data.md](../design/data.md)、[ADR 0030](../adr/0030-per-book-git-history.md)、[design/observability.md](../design/observability.md) |
| 一貫性（決めごと台帳） | ぶれてはいけない用語や決めごとは台帳に置き、毎回必ず見せる。候補は振り分けて決め、人が要るものだけ人に出す | [design/decision-ledger.md](../design/decision-ledger.md)、[ADR 0013](../adr/0013-decision-ledger.md) |
| 出典と調べ物 | 事実は資料を実際に開いて確かめ、開けなければ推測で支えない。見に行ったリンクは生ログからプログラムで集めて残す | [design/link-visits.md](../design/link-visits.md)、[ADR 0035](../adr/0035-record-visited-links.md) |
| 分野の違い | 要件書の項目・検査役の観点・確かめる道具・出典の方針は分野の設定に置き、共通の仕組みに混ぜない（これから：設定の土台） | [ADR 0019](../adr/0019-rename-and-domain-settings.md)、[migration.md](migration.md) |
| 層の向き | 依存は外から内へだけ。外部を呼ぶコードは adapters、内側は約束（Protocol）だけ。import-linter で CI が確かめる | [layers.md](layers.md)、[ADR 0022](../adr/0022-clean-architecture-import-linter.md) |
| API の約束 | すべての入口が同じ型付きの `/api/v1` を通る。正本は Pydantic の型で、OpenAPI を書き出し、壊す変更は CI で止める | [design/api.md](../design/api.md)、[ADR 0034](../adr/0034-one-typed-api-for-all-entrypoints.md) |
| テストのしかた | tests/ は src と同じ分け方。外部につながらずに動かせるよう、adapters を偽物（`adapters/fake/`、作り物の本）に取り替える | [contracts.md](contracts.md)、[development/contributing.md](../development/contributing.md) |
| 言葉 | 画面・本・文書・エージェントへの指示・コミットの要約は日本語。説明はやさしい言葉で、略語に頼らない。道具の言葉の定義は用語集（#187）に置く | [development/contributing.md](../development/contributing.md) 1 節 |

## 誤りの種類

どの誤りも、ループを止めずに扱う。「試行に数える」とは、章の試行の上限（上限まで不合格なら脇に置く）に数えること。

| 誤り | 例 | 扱い | 試行に数えるか |
| --- | --- | --- | --- |
| 利用枠の上限 | 5 時間・週の上限 | 戻る時刻まで待ち、同じノードをやり直す。分からなければ間隔を延ばして待つ（`workflow/runtime/limits.py`） | 数えない |
| 人の対応が要る | ログイン切れ | 決まった間隔で確かめ直し、1 回目から通知する。人が直せば続きから動く | 数えない |
| セッションのエラー | エージェントの子プロセスが落ちた | 3 回まで試し直し、続けばその試行を不合格にする（`application/retries.py`） | 数える |
| 検査で不合格 | 内容・出典の誤り | 指摘を返して書き直す。誤りだけで差し戻し、改善は差し戻さない | 数える |
| 試行の上限まで不合格 | 章が直らない | その章を要確認にして脇に置き、ほかの章を進める | ― |
| プロセスが死ぬ | 再起動・落ちた | launchd がサーバーを、見回りがループを起こし直し、チェックポイントから続ける | 数えない |
| 外部の失敗（控え・公開・通知） | push できない | 記録して画面に出す。本づくりは止めない（[context.md](context.md)） | 関わらない |
| API の失敗 | 入力の誤り・ぶつかり | Problem Details（RFC 9457）の形で返し、入口は `code` で分ける（`entrypoints/api/problems.py`） | 関わらない |

## 未決事項と推奨

| 未決 | 推奨 |
| --- | --- |
| 入口ごとの鍵と操作の記録（今は起動ごとのトークンだけ） | [design/api.md](../design/api.md) の計画どおり、Tailscale で外から開く前に入れる。外から開けるようにする PR の条件にする |
| 秘密を読む約束（ファイルと Parameter Store） | 「秘密を読む」約束を内側に置き、ファイル用と Parameter Store 用の adapters を作る（ロードマップ 5.1 節）。EC2 の段の最初に入れる |
| 誤りの種類ごとの数を見るか | 観測の基盤でメトリクスにする（[design/observability.md](../design/observability.md)）。待ちの時間・試し直しの回数・脇に置いた章の数を、品質と費用の画面に並べる |
