"""実行（runs/ の 1 回分）の型：一覧・概要・スパン・集計・セッションの生ログ（#146）。

実行のファイル（run.json・graph.json・checkpoint.json・live.json・domain.json・spans.jsonl）は
エンジン（workflow/）が書く。ここはその形を API の約束として書き下ろしたもの。
前の版のエンジンが書いたファイルも読めるよう、あとから足した項目には既定値を置く。
"""

from typing import Literal

from pydantic import Field, JsonValue, RootModel

from evertome.contracts import telemetry as semconv
from evertome.contracts.telemetry import SpanStatus
from evertome.entrypoints.api.schemas.common import ApiModel
from evertome.workflow.runtime.run_store import RunStatus

NodeKind = Literal["agent", "function", "subgraph", "end"]

# スパンの属性の値（OpenTelemetry の決まりどおり、文字・数・真偽か、その配列）
Scalar = str | int | float | bool
AttributeValue = Scalar | list[str] | list[int] | list[float] | list[bool] | None
Attributes = dict[str, AttributeValue]

# ---- 集計 ----


class UsageBucket(ApiModel):
    """スパンをまとめた数（エージェント・ノード・道具ごとなど）。"""

    count: int = Field(description="スパンの数")
    seconds: float = Field(description="かかった時間の合計（秒）")
    cost_usd: float = Field(description="API に換算した額（ドル）")
    errors: int = Field(description="失敗・拒否で終わったスパンの数")
    input_tokens: int = Field(
        validation_alias=semconv.INPUT_TOKENS, description="入力トークン（キャッシュの分を含む）"
    )
    output_tokens: int = Field(validation_alias=semconv.OUTPUT_TOKENS)
    cache_read_tokens: int = Field(
        validation_alias=semconv.CACHE_READ_TOKENS, description="入力のうちキャッシュから読んだ分"
    )
    cache_creation_tokens: int = Field(
        validation_alias=semconv.CACHE_CREATION_TOKENS, description="入力のうちキャッシュに書いた分"
    )


class RunTotals(UsageBucket):
    """実行全体の合計（トークンと額はエージェントのスパンだけを数える）。"""

    wait_seconds: float = Field(description="利用枠の待ちにかかった時間（秒）")


class SkillUse(ApiModel):
    configured: list[str] = Field(description="役に設定したスキル")
    loaded: list[str] = Field(description="セッションが読み込んだスキル")
    used: list[str] = Field(description="実際に使ったスキル")


class RunMetrics(ApiModel):
    """spans.jsonl から集計した数（記録は別に持たない）。"""

    totals: RunTotals
    by_role: dict[str, UsageBucket] = Field(description="役の名前ごと")
    by_node: dict[str, UsageBucket] = Field(description="「グラフ:ノード」ごと")
    by_context: dict[str, dict[str, UsageBucket]] = Field(
        description="文脈の項目（章の ID など）の名前 → 値ごと"
    )
    tools: dict[str, UsageBucket] = Field(description="道具の名前ごと")
    waits: dict[str, float] = Field(description="利用枠の種類ごとの待ち時間（秒）")
    outcomes: dict[str, dict[str, int]] = Field(description="「グラフ:ノード」→ 結果の札ごとの回数")
    skills: dict[str, SkillUse] = Field(description="役の名前ごと")
    edges: dict[str, int] = Field(description="エッジ（「元→先」）ごとの通った回数")


# ---- 実行の記録 ----


class RunRecord(ApiModel):
    """実行 1 回の記録（run.json）。"""

    run_id: str
    graph: str = Field(description="入口のグラフの名前")
    graph_version: str
    status: RunStatus
    started_at: str
    updated_at: str
    ended_at: str | None = None
    outcome: str | None = Field(default=None, description="入口のグラフが終わったノードの名前")
    error: str | None = None
    wait_until: str | None = Field(default=None, description="利用枠が戻る時刻（待っているとき）")
    wait_reason: str | None = Field(default=None, description="待つわけ（日本語の文）")
    wait_code: str | None = Field(
        default=None,
        description="待つわけの code（quota_reset・quota_unknown・blocked・network・retry_after・"
        "too_many_waits・too_far。#466）",
    )
    wait_values: dict[str, str] = Field(default_factory=dict, description="待つわけの値")
    resumed_at: list[str] = Field(default_factory=list, description="再開した時刻")


class RunListItem(RunRecord):
    totals: RunTotals


class RunPage(ApiModel):
    """実行の一覧の 1 ページ（新しく始めた順）。"""

    items: list[RunListItem]
    next_cursor: str | None = Field(description="続きがあれば、次に cursor に渡す値")


# ---- グラフ（graph.json） ----


class GraphNode(ApiModel):
    id: str
    kind: NodeKind
    outcomes: list[str] = Field(description="返しうる結果の札")
    label: str
    role: str | None = Field(description="agent：役の名前")
    function: str | None = Field(description="function：関数の名前")
    subgraph: str | None = Field(description="subgraph：子グラフの名前")
    exports: list[str] = Field(default_factory=list, description="子グラフから親へ書き戻すキー")


class GraphEdge(ApiModel):
    source: str
    on: str = Field(description="結果の札（* はどの札でも）")
    target: str
    when: str | None = Field(description="条件の名前（なければ常に通る）")
    label: str


class GraphDefinition(ApiModel):
    name: str
    version: str
    entry: str
    label: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    own_trace: bool = Field(
        default=False, description="子グラフとして入るたびに、新しいトレースを始めるか（#348）"
    )


class RoleSandbox(ApiModel):
    """Bash を閉じ込めて動かす設定（コードを動かす役だけ）。"""

    enabled: bool
    allowed_domains: list[str]
    extra_domains: str | None = Field(
        default=None,
        description="文脈によって通信先を足す関数の名前（前のバージョンの記録にはない）",
    )


class RoleDescription(ApiModel):
    """エージェントの役（関数は名前だけ）。"""

    name: str
    description: str
    allowed_tools: list[str]
    skills: list[str]
    required_skills: list[str] = Field(default_factory=list)
    protected_paths: str | None
    shared_paths: str | None = None
    output_schema: str | None = Field(description="構造化した出力の型の名前")
    output_handler: str | None
    prompt: str | None
    model: str | None
    max_turns: int | None
    max_budget_usd: float | None
    setting_sources: list[str]
    permission_mode: str
    sandbox: RoleSandbox | None = None


class GraphCatalog(ApiModel):
    """実行で使える全グラフと全役。"""

    entry: str = Field(description="入口のグラフの名前")
    graphs: dict[str, GraphDefinition]
    roles: dict[str, RoleDescription]


# ---- 今の位置（checkpoint.json） ----


class Frame(ApiModel):
    """グラフの入れ子 1 段。"""

    graph: str
    node: str
    context: dict[str, JsonValue] = Field(
        description="文脈（グラフごとに項目が違う。エンジンは中身を知らない）"
    )
    trace_id: str | None = Field(
        default=None, description="仕事の単位のグラフの段だけ：その段のトレースの ID"
    )


class CurrentNode(ApiModel):
    """実行中のノード。"""

    graph: str
    node: str
    span_id: str
    started_at: str


class Checkpoint(ApiModel):
    frames: list[Frame]
    step: int
    edge_counts: dict[str, int]
    current: CurrentNode | None = Field(description="ノードの切れ目では null")


# ---- スパン ----


class SpanEvent(ApiModel):
    name: str
    time: str
    attributes: Attributes


class SpanLink(ApiModel):
    """ほかのトレースのスパンへのリンク。"""

    trace_id: str
    span_id: str


class Span(ApiModel):
    """トレースの 1 区間（ノード・エージェント・道具・待ち）。

    トレースは仕事の単位（章の 1 試行など）で分かれる（#348）。単位の頭のスパンの
    parent_span_id は、それを呼んだ実行のノード（別のトレース）を指し、links でも両方向につなぐ。
    """

    trace_id: str = Field(description="トレースの ID（仕事の単位ごと）")
    span_id: str
    parent_span_id: str | None
    name: str
    start_time: str
    end_time: str | None = Field(description="まだ開いていれば null")
    status: SpanStatus | None = Field(description="まだ開いていれば null")
    attributes: Attributes = Field(description="graphloop.* と gen_ai.* の属性")
    events: list[SpanEvent]
    links: list[SpanLink] = Field(
        default_factory=list,
        description="ほかのトレースのスパンへのリンク（仕事の単位と、それを呼んだノード）",
    )


class LiveSpans(ApiModel):
    """開いているスパン（live.json）。"""

    open_spans: list[Span]


class SpanPage(ApiModel):
    """スパンの 1 ページ（記録した順）。

    スパンは追記だけで増え続けるので、next_cursor はいつも返す（続きを読む位置）。
    今ある分を読み切ったかは has_more で分かる。
    """

    items: list[Span]
    next_cursor: str = Field(description="次に cursor に渡す値（ここまで読んだ位置）")
    has_more: bool = Field(description="今あるスパンがまだ残っているか")


# ---- フェーズの表（domain.json） ----


class DomainTable(ApiModel):
    """本づくりのフェーズが出す、今の様子の表（章の一覧・修正項目など）。"""

    title: str = ""
    columns: list[str]
    rows: list[list[Scalar | None]]


class RunDetail(ApiModel):
    """実行の概要。stream の run・checkpoint・live・domain のイベントは、それぞれの項目の形。"""

    run: RunRecord
    graph: GraphCatalog | None
    checkpoint: Checkpoint | None
    live: LiveSpans | None
    domain: DomainTable | None


# ---- セッションの生ログ ----


class SessionLogEntry(RootModel[dict[str, JsonValue]]):
    """セッションのログの 1 行（Claude Agent SDK のメッセージそのもの）。

    形は SDK が決めるので、ここでは決めない（自由な形）。"""


class SessionLog(ApiModel):
    entries: list[SessionLogEntry] = Field(description="終わりから tail 行")
