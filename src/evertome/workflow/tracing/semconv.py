"""スパンの属性の名前。

gen_ai.* は OpenTelemetry の生成 AI 向けの規約（GenAI semantic conventions）に合わせる。
規約はまだ開発中（Development）で名前が変わることがあるので、名前はここだけに書く。
graphloop.* はこの仕組み独自の属性。

名前の一覧にはバージョンを付ける（OpenTelemetry に出すときの schema_url。#334）。名前を変えるときは
バージョンを上げ、古い名前も読めるようにする（docs/design/observability.md の約束 2）。
"""

from typing import Any

# 名前の一覧のバージョンと、OpenTelemetry の計装の名前
NAMES_VERSION = "1.0.0"
SCHEMA_URL = f"https://github.com/hrt-0522/evertome/schemas/graphloop/{NAMES_VERSION}"
INSTRUMENTATION_NAME = "graphloop"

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


def usage_attributes(usage: dict[str, Any] | None) -> dict[str, int]:
    """Anthropic の usage を規約の属性にする。

    規約の input_tokens はキャッシュの読み書きを含む。Anthropic の input_tokens は
    含まないので、足し合わせる。
    """
    if not usage:
        return {}
    plain_input = int(usage.get("input_tokens") or 0)
    cache_read = int(usage.get("cache_read_input_tokens") or 0)
    cache_creation = int(usage.get("cache_creation_input_tokens") or 0)
    return {
        INPUT_TOKENS: plain_input + cache_read + cache_creation,
        OUTPUT_TOKENS: int(usage.get("output_tokens") or 0),
        CACHE_READ_TOKENS: cache_read,
        CACHE_CREATION_TOKENS: cache_creation,
    }


def context_attributes(context: dict[str, Any], keys: list[str]) -> dict[str, Any]:
    """文脈のうち、トレースに残すキーだけを属性にする（値は文字列か数値に限る）。"""
    attributes = {}
    for key in keys:
        value = context.get(key)
        if isinstance(value, str | int | float | bool):
            attributes[CONTEXT_PREFIX + key] = value
    return attributes
