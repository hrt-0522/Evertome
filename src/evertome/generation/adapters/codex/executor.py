"""Codex は全役で read-only。検証した章の原稿だけをアプリが保存する。"""

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from jsonschema import ValidationError, validate
from openai_codex import CodexError as SDKError
from openai_codex.generated.v2_all import ModelReroutedNotification, ThreadStartParams
from openai_codex.models import ItemCompletedNotification
from openai_codex.types import (
    AskForApproval,
    SandboxMode,
    ThreadTokenUsageUpdatedNotification,
    TurnCompletedNotification,
    TurnStatus,
)

from evertome.contracts import telemetry as semconv
from evertome.generation.adapters.codex.session import CodexError, connect, failure
from evertome.generation.domain.evidence import invocation
from evertome.generation.domain.models import Resolved
from evertome.generation.domain.node_notes import noted
from evertome.workflow.model import NodeContext, NodeResult, Registry, Role, as_node_result
from evertome.workflow.runtime.runner import AgentExecutor

Data = dict[str, Any]
Turn = Callable[[NodeContext, Resolved, str, Data], Awaitable[Data]]


def strict(value: Any) -> Any:
    if isinstance(value, list):
        return [strict(v) for v in value]
    if not isinstance(value, dict):
        return value
    result = {k: strict(v) for k, v in value.items() if k != "default"}
    if result.get("type") == "object":
        result.update(required=list(result["properties"]), additionalProperties=False)
    return result


async def turn(ctx: NodeContext, model: Resolved, prompt: str, schema: Data) -> Data:
    async with connect() as server:
        params = ThreadStartParams(
            model=model.model_id,
            cwd=str(ctx.project_root),
            sandbox=SandboxMode.read_only,
            approval_policy=AskForApproval.model_validate("never"),
            ephemeral=True,
        )
        started = await server.thread_start(params)
        if started.model != model.model_id or started.model_provider != "openai":
            raise failure("unsupported model")
        policy = started.sandbox.root
        if (
            started.approval_policy != params.approval_policy
            or policy.type != "readOnly"
            or policy.network_access
        ):
            raise failure("unexpected permissions")
        ctx.span.set_attributes({semconv.RESPONSE_MODEL: started.model})
        if started.reasoning_effort and not model.choice.effort:
            ctx.span.set_attributes({"experiment.thread_effort": started.reasoning_effort.value})
        thread_id = started.thread.id
        response = await server.turn_start(
            thread_id, prompt, {"effort": model.choice.effort, "outputSchema": schema}
        )
        turn_id = response.turn.id
        output = ""
        try:
            while True:
                event = (await server.next_turn_notification(turn_id)).payload
                if isinstance(event, ThreadTokenUsageUpdatedNotification):
                    total = event.token_usage.total
                    ctx.span.set_attributes(
                        {
                            semconv.INPUT_TOKENS: total.input_tokens,
                            semconv.OUTPUT_TOKENS: total.output_tokens,
                            semconv.CACHE_READ_TOKENS: total.cached_input_tokens,
                        }
                    )
                elif isinstance(event, ModelReroutedNotification):
                    raise failure("unsupported model")
                elif isinstance(event, ItemCompletedNotification):
                    item = event.item.root
                    if item.type == "agentMessage":
                        output = item.text
                elif isinstance(event, TurnCompletedNotification):
                    if event.turn.status != TurnStatus.completed:
                        raise failure(str(event.turn.error))
                    break
        except asyncio.CancelledError:
            try:
                async with asyncio.timeout(2):
                    await server.turn_interrupt(thread_id, turn_id)
            except (SDKError, OSError, TimeoutError):
                pass  # 中断要求に失敗しても、接続を閉じて元のキャンセルを伝える。
            raise
        finally:
            server.unregister_turn_notifications(turn_id)
    return json.loads(output)


def save(root: Path, chapter: str, draft: str, references: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", chapter) or not draft.strip():
        raise ValueError
    directory = root / "manuscript" / chapter
    if directory.resolve() != directory.absolute():
        raise ValueError
    directory.mkdir(parents=True, exist_ok=True)
    for name, content in (("references.tsv", references), ("draft.html", draft)):
        with NamedTemporaryFile(dir=directory, mode="w", encoding="utf-8", delete=False) as f:
            f.write(content)
        Path(f.name).replace(directory / name)


class RoutedExecutor:
    def __init__(self, claude: AgentExecutor, overrides: dict[str, Resolved], call: Turn = turn):
        self.claude = claude
        self.overrides = overrides
        self.call = call

    def preflight(self, registry: Registry, graph_names: list[str]) -> list[str]:
        return self.claude.preflight(registry, graph_names)

    async def __call__(self, node_context: NodeContext, role: Role) -> NodeResult:
        ctx = node_context
        key = {
            "revision_content_reviewer": "content_reviewer",
            "revision_citation_reviewer": "citation_reviewer",
            "planner_detail": "planner",
            "planner_outline": "planner",
            "part_reviewer": "consistency_reviewer",
            "cross_reviewer": "consistency_reviewer",
            "fixer": "writer",
        }.get(role.name, role.name)
        model = self.overrides.get(key)
        if role.name == "fixer" and model and model.choice.provider == "codex":
            model = None
        attributes = {
            semconv.REQUEST_MODEL: role.model or "",
            "experiment.book": ctx.project_root.name,
            "experiment.role": role.name,
            "experiment.provider": model.choice.provider if model else "claude",
        }
        if model:
            attributes.update(
                {
                    "experiment.family": model.choice.family,
                    "experiment.policy": model.choice.policy,
                    "experiment.resolved_id": model.model_id,
                }
            )
            optional = {
                "experiment.requested_version": model.choice.version,
                "experiment.resolved_version": model.version,
                "experiment.requested_effort": model.choice.effort,
            }
            attributes.update({k: v for k, v in optional.items() if v is not None})
        ctx.span.set_attributes(attributes)
        ctx.span.add_event("experiment.invocation", attributes)
        if not model or model.choice.provider == "claude":
            return await self.claude(ctx, role)
        if (
            key not in ("writer", "content_reviewer")
            or not role.output_handler
            or not role.output_schema
        ):
            return NodeResult("error", **noted("codex_role"))
        schema = strict(role.output_schema)
        prompt = role.prompt(ctx)
        if key == "writer":
            schema["properties"].update(draft={"type": "string"}, references={"type": "string"})
            schema["required"] += ["draft", "references"]
            prompt += (
                "\n書き込みはせず、draft に draft.html、references に references.tsv の全文を返す。"
            )
        try:
            data = await self.call(ctx, model, prompt, schema)
            ctx.span.set_attributes(
                invocation("openai-codex" if self.call is turn else "substitute", prompt, data)
            )
            validate(data, schema)
            if key == "writer":
                save(
                    ctx.project_root,
                    ctx.context["chapter_id"],
                    data.pop("draft"),
                    data.pop("references"),
                )
        except CodexError as exc:
            return NodeResult("error", note=str(exc))
        except (ValueError, ValidationError, OSError, KeyError, TypeError):
            return NodeResult("error", **noted("codex_output"))
        return as_node_result(role.output_handler(ctx, data))
