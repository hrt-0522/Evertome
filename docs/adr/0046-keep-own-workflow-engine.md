# 0046. エンジン（graphloop）は既製のフレームワークを使わず、自作のまま持つ

- 日付：2026-12-11
- 状態：採用（[0008](0008-graph-engine-with-otel.md) の「ほかの案」を、比べ直した結果で補う）

## 状況

[0008](0008-graph-engine-with-otel.md) でループをグラフのデータで持つエンジン（graphloop、今の `src/textbook_creator/workflow/`）を作った。そのとき LangGraph などの既製のフレームワークと比べた記録はない。本人が理由を尋ね、記録がないと分かったので、今の姿で比べ直して残す。

本人の問い：フレームワークを使わずに作る経験が大事なら、観測も OpenTelemetry を使わずに自作すべきという話にならないか。

今のエンジンが持つもの（[design/workflow-engine.md](../design/workflow-engine.md)）：ノード・つなぎ・結果のグラフ、子グラフ、ノードごとの続きの印（落ちても続きから動く）、利用枠が戻る時刻まで待つ（試行に数えない）、Stop はノードの切れ目で止まる、グラフのバージョンが変わったら同じ実行の続きを断る、スパンの記録。並列のノードはない。`workflow/` 全体で約 1,800 行。

## 決定

- エンジンは自作のまま持つ。LangGraph・Pydantic AI のグラフ・Temporal や DBOS などの「止まっても続きから動く実行」の基盤には移さない。
- 線を引く決まりを次のようにする。この ADR はエンジンの判断で、ほかの部品にも同じ決まりを当てる。
  - **約束（データの形・つなぎ方）は標準に合わせる。** 記録は OpenTelemetry の形と OTLP で出す（[0037](0037-otlp-and-contracts-first.md)）。API は OpenAPI と Problem Details。外の道具や将来のサービスとつながる部分は、自作の形にしない。
  - **間違えると危ないもの・自作の学びが少ないものは外に任せる。** ログイン（[0044](0044-sso-with-external-identity-provider.md)）、トークンの確かめ、トレースを探る画面（0037）。
  - **中の仕組みは、学びになるなら自作してよい。** エンジンはこれにあたる。ただし外から見える約束（記録の名前 `graphloop.*`、グラフのデータの形）は標準や公開できる形にそろえる。
- 次のどれかが要るようになったら、この判断を見直す。
  - 並列のノードや、複数の機械にまたがる実行（EC2 に移すときなど）。
  - 何日も止まって待つ実行や、機械が落ちても別の機械で続ける実行。このときは、エンジンを捨てるより先に、続きの印の置き場を DBOS や Temporal などに替える（エンジンの下に敷く）形を比べる。

## 理由

- 本人の方針：フレームワークを使わずに作る経験も大事（2026-12-11）。この道具は設計を学ぶ場でもある（[ロードマップ](../product/roadmap/2026-12-08.md) の目的）。
- OpenTelemetry を使うことと矛盾しない。OpenTelemetry で使うのは「記録の形と送り方の決まり」で、仕組みを肩代わりしてもらうのではない。エンジンを自作しても、出す記録が標準の形なら、Jaeger や Phoenix などの外の道具でそのまま見られる。逆に記録の形を自作すると、外の道具とつながらず、学びも「自分だけの形」で終わる。
- 今の要件は自作の範囲で足りている。続きから動く・利用枠を待つ・Stop はノードの切れ目、はどれも動いている。並列のノードは、仕上げで要らないと決めた（design/workflow-engine.md）。
- 既製のものに移すと、ループの止め方・待ち方の決まり（[0003](0003-quality-first-no-model-downgrade.md)、プロジェクトの「ループは止めない」）を、そのフレームワークの形に合わせて作り直すことになる。

## ほかの案

- **LangGraph**（1.2 系）：状態を持つグラフ、チェックポイントで続きから動く、人の確認で止める（interrupt）、ノードごとの時間切れ、とエンジンと同じことをそろえている。グラフのエンジンとしてはいちばん近い。ただし続きの印は段（super-step）ごとで、段の途中で落ちたノードは頭からやり直す。記録の見る道具は LangSmith が中心で、OpenTelemetry の形で出すにはつなぎが要る。移すと、学びが「LangGraph の使い方」になる。
- **Pydantic AI とそのグラフ**：型付きの出力に強く、止まっても続きから動く実行の基盤（Temporal・DBOS・Prefect など）につなげられる。ただしエージェントを動かす層を Claude Agent SDK から替えることになり、[0007](0007-move-to-agent-sdk.md) で決めたフック・セッションの扱いを作り直す。
- **Temporal・DBOS など、止まっても続きから動く実行の基盤を直接使う**：落ちても続ける仕組みとしては本格的。今は 1 台の Mac で動き、続きの印をファイルで持てば足りる。複数の機械にまたがるようになったら、上の見直しの条件で比べる。
- **Claude Agent SDK だけで書く（グラフを持たない）**：流れがコードの中に埋もれ、画面でグラフを見せられない（0008 でやめた形）。

## 結果

- [0008](0008-graph-engine-with-otel.md) の「ほかの案」の「検討した記録は見つからない」は、この ADR で比べ直した。
- 観測の作りは、0037 のとおり OpenTelemetry の API に移す。今の `tracer.py` は名前を規約に合わせた自作で、OpenTelemetry のライブラリはまだ使っていない。
- 見直しの条件が来たら、この ADR を置き換える ADR を書く。

## 出典

- 2026-12-11 の本人の発言：「フレームワーク使わずに作る経験も大事だから」「比べ直して ADR 残すか」
- [LangGraph：止まっても続きから動く実行](https://docs.langchain.com/oss/python/langgraph/durable-execution)、[LangChain と LangGraph の 2026 年の変化](https://www.developersdigest.tech/blog/langchain-langgraph-whats-new-2026)
- [Pydantic AI：止まっても続きから動く実行](https://pydantic.dev/docs/ai/durable-execution/overview/)、[Temporal の LangGraph のつなぎ](https://temporal.io/blog/temporal-langgraph-plugin-durable-execution)
