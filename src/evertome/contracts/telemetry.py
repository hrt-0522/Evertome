"""約束 2「記録の名前と形」（#502。docs/design/observability.md の約束 2、ADR 0091）。

記録（テレメトリー）の属性・出来事・種類の名前の一覧と、spans.jsonl の 1 行（スパン 1 つ）の形。
記録を作るエンジンも、読む観測の基盤も、ここだけを見る（観測の基盤はエンジンを import しない）。

gen_ai.* は OpenTelemetry の生成 AI 向けの規約（GenAI semantic conventions）に合わせる。
規約はまだ開発中（Development）で名前が変わることがあるので、名前はここだけに書く。
graphloop.* はエンジン独自の属性。

名前の一覧にはバージョンを付ける（OpenTelemetry に出すときの schema_url。#334）。
名前や形を変えるときはバージョンを上げ、古い名前も読めるようにする。
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

# 名前の一覧のバージョンと、OpenTelemetry の計装の名前
NAMES_VERSION = "1.0.0"
SCHEMA_URL = f"https://github.com/hrt-0522/evertome/schemas/graphloop/{NAMES_VERSION}"
INSTRUMENTATION_NAME = "graphloop"
# スパンの 1 行の形の JSON Schema のバージョン（名前の一覧の大きいバージョン）
SPAN_RECORD_SCHEMA_VERSION = NAMES_VERSION.split(".")[0]

# 規約の名前
OPERATION_NAME = "gen_ai.operation.name"
PROVIDER_NAME = "gen_ai.provider.name"
AGENT_NAME = "gen_ai.agent.name"
CONVERSATION_ID = "gen_ai.conversation.id"
REQUEST_MODEL = "gen_ai.request.model"
RESPONSE_MODEL = "gen_ai.response.model"
INPUT_TOKENS = "gen_ai.usage.input_tokens"
OUTPUT_TOKENS = "gen_ai.usage.output_tokens"
CACHE_READ_TOKENS = "gen_ai.usage.cache_read.input_tokens"
# 文書によって cache_creation と cache_write の 2 つの名前がある。前者に合わせる
CACHE_CREATION_TOKENS = "gen_ai.usage.cache_creation.input_tokens"
TOOL_NAME = "gen_ai.tool.name"
TOOL_CALL_ID = "gen_ai.tool.call.id"
SKILL_NAME = "gen_ai.skill.name"
ERROR_TYPE = "error.type"

OPERATION_WORKFLOW = "invoke_workflow"
OPERATION_AGENT = "invoke_agent"
OPERATION_CHAT = "chat"
OPERATION_TOOL = "execute_tool"
PROVIDER_ANTHROPIC = "anthropic"

# この仕組み独自の名前
GRAPH = "graphloop.graph"
NODE = "graphloop.node"
NODE_KIND = "graphloop.node_kind"
OUTCOME = "graphloop.outcome"
EDGE = "graphloop.edge"
CONTEXT_PREFIX = "graphloop.context."
COST_USD = "graphloop.cost_usd"
NUM_TURNS = "graphloop.num_turns"
SKILLS_CONFIGURED = "graphloop.skills.configured"
SKILLS_LOADED = "graphloop.skills.loaded"
SKILLS_USED = "graphloop.skills.used"
TOOLS_LOADED = "graphloop.tools.loaded"
PERMISSION_MODE = "graphloop.permission_mode"
WAIT_UNTIL = "graphloop.wait.until"
WAIT_LIMIT_TYPE = "graphloop.wait.limit_type"
NOTE = "graphloop.note"
NOTE_CODE = "graphloop.note_code"  # 説明の言い方（#470）
NOTE_VALUES = "graphloop.note_values"  # 差し込む値（JSON の文字）
SESSION_LOG = "graphloop.session_log"
# spans.jsonl のトレースとスパンの ID（OpenTelemetry に出したスパンから spans.jsonl を引くため）
RECORD_TRACE_ID = "graphloop.record.trace_id"
# 仕事の単位のトレースの頭のスパンに付ける、単位の名前（グラフの名前。#348）
TRACE_UNIT = "graphloop.trace.unit"
RECORD_SPAN_ID = "graphloop.record.span_id"
# spans.jsonl の状態（OpenTelemetry の状態は ok・error だけなので、止めた・断ったはここに残す）
STATUS = "graphloop.status"

# スパンの種類（graphloop.kind）。ダッシュボードが色分けに使う
KIND = "graphloop.kind"
KIND_RUN = "run"
KIND_GRAPH = "graph"
KIND_NODE = "node"
KIND_AGENT = "agent"
KIND_CHAT = "chat"
KIND_TOOL = "tool"
KIND_WAIT = "wait"

# 出来事（span events）の名前
EVENT_EDGE_TAKEN = "edge.taken"
EVENT_GUARD_DENIED = "guard.denied"
EVENT_SKILL_MISSING = "skill.missing"
EVENT_SKILL_UNUSED = "skill.unused"
EVENT_RATE_LIMITED = "rate_limited"
EVENT_SESSION_RETRY = "session.retry"  # 利用枠の上限のあと、同じノードをやり直した
EVENT_VIOLATION = "role.violation"


# スパンの状態。止めた（interrupted）・断った（denied）は失敗ではない
SpanStatus = Literal["ok", "error", "interrupted", "denied"]


class RecordModel(BaseModel):
    # 属性の中身は増えていくので、形を決めるのは枠だけ。知らない枠は断る
    model_config = ConfigDict(frozen=True, extra="forbid")


class SpanEventRecord(RecordModel):
    name: str = Field(description="出来事の名前（EVENT_*）")
    time: str = Field(description="起きた時刻（ISO 8601）")
    attributes: dict[str, Any] = Field(description="出来事の属性")


class SpanLinkRecord(RecordModel):
    trace_id: str = Field(description="つないだ先のトレースの ID")
    span_id: str = Field(description="つないだ先のスパンの ID")


class SpanRecord(RecordModel):
    """spans.jsonl の 1 行。終わったスパン 1 つ。"""

    trace_id: str = Field(description="トレースの ID（32 桁の 16 進）")
    span_id: str = Field(description="スパンの ID（16 桁の 16 進）")
    parent_span_id: str | None = Field(description="親のスパンの ID（頭のスパンは null）")
    name: str = Field(description="スパンの名前")
    start_time: str = Field(description="始まった時刻（ISO 8601）")
    end_time: str | None = Field(description="終わった時刻（ISO 8601。開いているあいだは null）")
    status: SpanStatus | None = Field(description="状態（開いているあいだは null）")
    attributes: dict[str, Any] = Field(description="属性（名前はこの一覧）")
    events: list[SpanEventRecord] = Field(description="出来事")
    links: list[SpanLinkRecord] = Field(description="ほかのトレースのスパンへのリンク")


def span_record_json_schema() -> dict[str, Any]:
    """spans.jsonl の 1 行の JSON Schema（Draft 2020-12）。"""
    schema = SpanRecord.model_json_schema(mode="validation")
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"https://github.com/hrt-0522/evertome/contracts/span-record.v{SPAN_RECORD_SCHEMA_VERSION}.schema.json",
        **schema,
        "description": "約束 2：記録の形。spans.jsonl の 1 行（終わったスパン 1 つ）",
    }
