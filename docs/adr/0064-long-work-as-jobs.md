# 0064. 残りの長い処理を仕事（202）にそろえ、結果の一言を仕事に残す

- 日付：2026-12-12
- 状態：採用（#269）

## 状況

#149 で仕事（job）の資源を作り、要件定義の 3 つ（ターン・見積もり・設計書の書き換え）と LLM の採点（#346）を仕事にした。ほかの長い処理は、要求の中で終わるまで待っていた。公開・戻すは git の clone・push を待つので数十秒から数分、控えのリポジトリを作る・控えを送るは GitHub と push を待つ。台帳の振り分けと機械の検査の取り込みは全章の原稿を読む。要求の中で待つと、画面は答えが来るまで何も分からず、接続が切れると結果が失われ、CLI・MCP は時間切れになる。チャットのターンは仕事として記録していたが、答えは仕事ではなくチャットの状態だった。

## 決定

1. 次の操作は、受け付けたら `202` と `Location: /api/v1/jobs/{id}` と仕事（`JobInfo`）を返す。どれも `Idempotency-Key` を受け取る
   - `:publish`（種類 `publish`）・`:rollback`（`rollback`）：結果は `/deployments`
   - `backup:create-repository`（`backup_repository`）・`backup:push`（`backup_push`）：結果は `/backup`
   - `ledger:triage`（`ledger_triage`）：結果は `/ledger`
   - `revisions:import-checks`（`check_import`）：結果は `/revisions`
   - `chat/messages`（`chat_turn`）：結果は `/chat`
2. 前に分かる問題は、受け付ける前に確かめて今までどおり断る（公開の設定・公開用の名前・テスト公開に出ていない・戻せないリリースは 400、控えの If-Match は 412）。確かめるだけの関数を分けた（`check_publish`・`check_roll_back_book`、配布の基盤の `check_promote`・`check_roll_back`）。受け付けたあとの失敗（git・GitHub）は、仕事の `error` に人に見せる文で残す（例「公開に失敗しました：…」「控えのリポジトリを作れませんでした：…」）。前の 502 はなくなる
3. 仕事に `summary`（結果の一言、人が読む文）を足す。仕事の関数（`Work`）が文を返したら、成功のときに記録する。公開は「テスト公開しました（preview ブランチ・commit …）。…。本の URL：…」、振り分けは振り分けの報告、取り込みは足した数。前の記録には無い（`null`）
4. 列（同じ本で 1 つずつ動かす仕事の組）を足す。配布（公開・戻す・控えを作る・送る。どれも git の同じ置き場を使う）と、取り込み（台帳の振り分け・機械の検査の取り込み。どちらも修正項目を足す）。動いていれば 409 `job_busy`
5. 答えの形が変わるので、使わなくなった `PublishResult`・`LedgerTriage`・`ImportedRevisions` の型は消す（API の破壊的な変更。`api-breaking` の印）
6. 画面は `useAwaitJob`（`web/src/api/hooks.ts`）で、受け付けた仕事が終わるのを待つ。数秒おきには読まず、仕事が進んだ知らせ（`job.updated`）で読み直す。終わったら `summary` を出し（中の URL はリンクにする）、結果の資源を読み直す。失敗はその理由を出す

## 理由

- 長い処理を同じ形にすると、どの入口（画面・CLI・MCP）も「受け付けた → 仕事を見る → 結果を読む」の 1 つの流れで扱える。接続が切れても、仕事と結果は残る
- 前に分かる問題まで仕事にすると、押してすぐ分かる誤り（設定がない）まで、仕事を開くまで分からなくなる。受け付ける前に断る方が早く、何も記録しない
- 結果を資源（配布の記録・控えの状態）から読み直すだけでは、「何もしなかった」「足した数」のような一回限りの報告が残らない。仕事に一言を残すと、あとから仕事の一覧でも読める
- ワーカーのプロセスに移すとき（#270）も、仕事の形と列はそのまま使える

## ほかの案

- 全部を要求の中で待つ（今まで）：上の理由で、長い処理に向かない
- 結果を型付きの項目で仕事に持たせる（`result: PublishResult | …`）：種類ごとに型が増え、仕事の型が大きくなる。結果の資源は `result_url` で読めるので、仕事には人が読む一言だけを置く
- 確かめも仕事の中でする：押してすぐ分かる誤りが遅れて見える（2 の理由）

## 結果

- CLI・MCP は、これらの操作のあと `GET /jobs/{id}` で終わりを待つ（または `/events`）
- 設計書は [design/api.md](../design/api.md) 4 節、[design/clients/web.md](../design/clients/web.md)、[design/clients/cli.md](../design/clients/cli.md)、[design/clients/mcp.md](../design/clients/mcp.md)、[product/requirements.md](../product/requirements.md)（FR-OP-06）、[architecture/risks.md](../architecture/risks.md)（D2）、[architecture/glossary.md](../architecture/glossary.md)。使い方（manual）は公開・控え・台帳・修正・チャットの節

## 出典

- Issue #269、#149（仕事の資源）、#270（ワーカーへの移し替え）
- [0034](0034-one-typed-api-for-all-entrypoints.md)（型付きの API を全部の入口で使う）
