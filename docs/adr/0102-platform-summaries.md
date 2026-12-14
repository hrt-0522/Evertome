# 0102. 基盤のトップに、本をまたいだ数字と要約の欄を置く（今ある API を画面でまとめる）

- 日付：2026-12-14
- 状態：採用（#514）

## 状況

4 つの基盤のトップ（`/generation`・`/evaluation`・`/observability`・`/delivery`。[0103](0103-console-shell-by-platform.md)）は、基盤がすることの説明と、本をまたいだページ・本ごとの入口を並べるだけだった。本人（2026-12-14）がイメージ画像（3-observability-beige.png）で選んだのは、AWS の各サービスのダッシュボードのように、上に数字、下に要約の欄があり、そこから中へ入る形である。採点の推移の API（`GET /books/{id}/evaluations/trend`、#506）もそろった。

## 決定

1. 基盤ごとに、全部の本で数える数字の欄と、要約の欄を置く
   - 生成：動いているループ・脇に置いた章・今日の実行（失敗の数）・あなたの番。欄は動いている本と、今日の実行（グラフごと）
   - 評価：採点した本・平均点。欄は本ごとの採点の推移（いちばん新しい平均点、前回からの差、合格の章、採点の回数）
   - 観測：トレース（24 時間、単位ごと）・不合格と失敗（終わった仕事のうちの割合）・仕事 1 つの時間（中央値と遅い方 1 割）・費用（今日）。欄は役ごとの仕事の数、失敗と待ち（利用枠の戻り待ちを含む）、最近のトレース
   - 配布：公開中の本・出し直せる本・控えが遅れている本。欄は本ごとの公開・テスト公開・控え
2. 新しい集計の API は足さない。`GET /traces?since=`・本ごとの `GET /runs`・`GET /status`・本ごとの `GET /evaluations/trend` を画面が読んでまとめる。まとめる関数は `lib/platformSummary.ts`（と Console Home の `lib/consoleHome.ts`）に置いてテストする
3. 観測の「役ごと」は、時間ではなく**加わった仕事の数**にする。トレースの一覧は役の名前しか持たず、役ごとの時間を出すにはスパンを全部読む必要があるため

## 理由

- 基盤のトップに来る人の問いは「この基盤で、今どこか悪いところがあるか」で、数字と短い一覧で答えるのが速い。Console Home（[0100](0100-console-home.md)）は全基盤を薄く、基盤のトップは 1 つの基盤を少し深く見せる
- 数の決め方はサーバーのまま（待ち・あなたの番・控え・結果）にし、画面は数えるだけにする（[0059](0059-status-board-and-your-turn-on-the-server.md)）
- 観測の基盤を DuckDB で読む作り（[0092](0092-duckdb-reads-records-in-place.md)、#505）が進めば、本をまたいだ集計の API（#382）に置き換えられる。それまでは本の数だけ要求が増えるが、1 人で数十冊の規模なら困らない

## ほかの案

- **基盤ごとの集計の API（`GET /platforms/{name}/summary`）を今足す**：1 回で読めるが、観測の基盤の分け直しの最中で、#382 と同じ集計を 2 か所に作ることになる
- **役ごとの時間をスパンから数える**：本をまたいでスパンを全部読むのは重い。観測の基盤の集計（DuckDB）でやる
- **評価のトップに点の折れ線グラフを置く**：本が増えると線が重なって読めない。今は表で本ごとに前回からの差を出し、線は本の Scores で見る

## 結果

- `components/platform/PlatformSummary.tsx`・`lib/platformSummary.ts`・`useScoreTrends`・`api.scoreTrend` を足した。採点の推移の控えは evaluations の下に置き、採点の知らせで一緒に読み直す
- 使い方の「画面の見方」「画面ごとの部品」と写真（platform-observability）を直した
- Console Home の動いている本のフェーズの名前を、英語の画面でも訳すようにした

## 出典

- Amazon CloudWatch の自動ダッシュボード（サービスごとの要約）：https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch_Automatic_Dashboards_Focus_Service.html
