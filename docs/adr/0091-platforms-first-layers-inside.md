# 0091. フォルダは基盤を第一の分け方にし、どの基盤の中も同じ 3 層にそろえる

- 日付：2026-12-14
- 状態：採用（[0022](0022-clean-architecture-import-linter.md) の「`src/evertome/` の直下に層を並べる」を置き換える。層の向きと import-linter で縛る考え方は 0022 のまま。移り方は #502〜#507）

## 状況

`src/evertome/` の直下で、層による分け方と基盤による分け方が同じ高さに混ざっていた。配布（`delivery/`）と評価（`evaluations/`）は「基盤の中に domain・application・adapters」なのに、生成だけは `domain/`・`application/`・`adapters/` が直下にばらけていた。観測は基盤としての置き場がなく、記録を置く・読む・集計する仕事が、エンジンの `workflow/tracing/`（`tracer.py` が OpenTelemetry の API と `spans.jsonl`・`live.json` の両方に書く、`metrics.py` が集計する）と `workflow/runtime/reader.py`（スパンを読み仕事の単位に切る）と `application/traces.py` に散らばり、画面の API がそれを直接読んでいた。

本人は 2026-12-14 に「プラットフォームを第一の分離軸とし、その内部で必要に応じてレイヤードアーキテクチャを採用する構成」にしたい、各基盤を独立して開発・拡張・運用できるようにしたい、論理の分離と物理（プロセス）の分離は分けて考える、と指示した。

## 決定

- 直下は、基盤 4 つ（`generation/`・`evaluation/`・`observability/`・`delivery/`）、どの基盤にも属さない部品 3 つ（エンジン `workflow/`・約束 `contracts/`・共通 `common/`）、組み立てと窓口 `entrypoints/`、同梱の使い方 `manual/` にする。
- どの基盤の中も `domain/`・`application/`・`adapters/` の 3 層にそろえ、向き（adapters・application → domain、application は adapters を知らない）も同じ決まりで縛る。基盤ごとに中の形を変えない（評価に evaluators・metrics・analytics、観測に collectors・traces・metrics・logs といった種類のフォルダは作らない）。
- 4 つの基盤は互いを import しない。import-linter の「独立（independence）」の契約 1 本で縛る。基盤とエンジンが使ってよいのは `contracts/`・`common/`・OpenTelemetry の API だけ。生成はエンジンも使う。ほかの基盤もエンジンを使ってよい（エンジンは共通の部品）。
- 2 つ以上の基盤をつなぐのは `entrypoints/` だけ（今の `publishing.py`・`evaluating.py` と同じ形）。評価の結果を生成に返すときも、生成の domain に口（Protocol）を置き、`entrypoints/` が差し込む。
- エンジンは自分の実行の記録を**作る**（計装）責任だけを持つ。記録を**置く・読む・集計する**のは観測、**集める**のは既製の OpenTelemetry Collector（設定は `infra/`）、**見せる**のは画面と既製のトレースの道具。エンジンは終わったスパンを口（`SpanSink`）に渡し、ファイルに書く実装は観測の adapters に置いて `entrypoints/` が差し込む。記録の名前の一覧とスパンの形は約束 2 として `contracts/telemetry.py` に置き、エンジンと観測はそこだけを見る。
- 本の言葉（章・周・関門の判定）への読み替えは生成に残す。観測は実行・グラフ・ノード・エージェント・仕事の単位という一般の言葉で答え、本の ID などは属性として素通しで集計する。
- 評価の基盤の名前を `evaluations/` から `evaluation/` に変え、ほかの基盤と名前の形をそろえる。API の道（`:evaluate`）は変えない。
- 今は 1 つのプロセスのまま。組み立ての場所も `entrypoints/` の 1 か所に置く。

### 物理で分けるときの道筋

組み立てを 1 か所にするのは、今はプロセスが 1 つだからで、物理で分けないと決めたのではない。別のサービスにするときは、次の順で進め、基盤の domain と application は書き直さない。

1. 分ける前（1 プロセスのまま）：API のルーターを基盤ごとの束にする。基盤をまたぐ処理は、相手の application の入口を呼ぶだけにし、相手の置き場のファイルを直接読まない。
2. 1 つ分ける：その基盤に `<基盤>/entrypoints/`（自分の API・CLI・起動）と自分の OpenAPI を足す。今の口の実装を「関数を呼ぶ」から「その API を HTTP で呼ぶ」に差し替える（adapters の 1 ファイル）。待つ必要のない知らせは、呼び出しでなく出来事の列にする。各基盤の記録の置き場は、その基盤だけが持つ。分けた基盤の entrypoints が import してよいのは、自分の基盤・約束・共通だけ、という契約をそのとき足す。
3. 全部分けたあと：今の `entrypoints/` は、クライアントの入口（API の関所）と、基盤をまたぐ流れの指揮役になる。トレースの文脈（`traceparent`）とログインのトークン（[0044](0044-sso-with-external-identity-provider.md)）を引き継ぐ。クライアントからは 1 つの API に見えるままにする（[0034](0034-one-typed-api-for-all-entrypoints.md)）。

分ける順は、観測 → 評価 → 配布を推奨する。観測は Collector が入れば記録を網で受け取るだけになり、他の基盤との約束が OTLP と問い合わせの API だけで済む。生成はエンジンとワーカーを持つ核なので最後まで残す。インフラの形に合わせるときも、まず同じイメージを「どの基盤を起こすか」の引数で別のコンテナとして動かし、出す時期や担当が基盤ごとに違ってきたらパッケージを分ける。

## 理由

- 基盤ごとに変わる理由と時期が違う（関心の分離・単一責任）。基盤を第一の分け方にすると、フォルダを見ただけで何の基盤かが分かり、1 つの基盤を直すときに触る場所がそのフォルダに閉じる。
- 種類のフォルダを層と同じ高さに並べると、直したい混ざり方が一段下でまた起きる。中の形が基盤ごとに違うと、読む人も CI の縛りも基盤ごとに覚え直しになる。
- 集める・まとめて送る・置き場に書くは OpenTelemetry Collector の仕事そのもので、自作すると [0037](0037-otlp-and-contracts-first.md) の「約束は標準に合わせる」に反する。traces・metrics・logs は OpenTelemetry のデータの形で、責任の分け方ではない（画面も「答える問い」で分ける。design/observability.md）。
- エンジンが観測の置き場や読み方を知っていると、置き場を Collector に替えるときにエンジンを直すことになる。口を挟めば（依存関係逆転）、置き場を替えてもエンジンのコードは変わらない。
- 論理の分離を今 CI で縛っておけば、物理の分離はそのとき 1 つの基盤ずつ、口の実装の差し替えでできる。最初からプロセスを分けると、境目を誤ったときの直しが大きい（0037 と同じ理由）。

## ほかの案

- 指示書の構成案どおり、基盤ごとに中の形を変える（evaluators・metrics・analytics、collectors・traces・metrics・logs、基盤ごとの entrypoints）：上の理由でやめた。基盤ごとの entrypoints は、物理で分ける段で足す。
- 生成を直下に置いたまま、観測だけを足す：生成だけ層が直下にある混ざり方が残る。あとに回すほど import の書き換えが増え、開いている PR とぶつかりやすくなる。
- 基盤ごとに別のパッケージ（配布物）にする：出す時期も担当も今は同じで、手間だけが増える。

## 結果

- 目標の構成は [architecture/folders.md](../architecture/folders.md) の「目指す形」、層の向きは [architecture/layers.md](../architecture/layers.md)。観測の中の形は [design/observability.md](../design/observability.md)、評価は [design/evaluation.md](../design/evaluation.md)。
- 移り方（それぞれ振る舞いと API の形を変えない PR にする）：約束 2 を型に（#502）→ 観測の基盤を立てる（#503）→ エンジンは口に渡すだけ（#504）→ 観測に DuckDB（#505、[0092](0092-duckdb-reads-records-in-place.md)）→ 評価の改名と DuckDB（#506）→ 生成を `generation/` にまとめる（#507。#496 のあと、開いている PR がないときに 1 本で）。
- Claude の呼び方（`adapters/claude/`）は生成に置く。評価は LLM の採点役を自分の口で決め、`entrypoints/` が Claude の部品を差し込む。3 つめの基盤が LLM を呼ぶようになったら、エンジンと同じく共通の部品に出す。

## 出典

- [#501](https://github.com/hrt-0522/evertome/issues/501)
- 2026-12-14 本人の指示書「Evertome アーキテクチャ改善指示」と、物理の分離への道筋の問い（スレッド「プラットフォームごとに責任を分ける」）
- [Contract types: independence](https://import-linter.readthedocs.io/en/stable/contract_types/independence/)（import-linter）
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/)
