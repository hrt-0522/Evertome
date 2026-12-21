import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from evertome.generation.adapters.codex.executor import RoutedExecutor
from evertome.generation.domain.models import Choice, Resolved
from evertome.workflow.model import NodeResult, Role


def test_route_and_protect(tmp_path):
    ctx = Mock(project_root=tmp_path, context={"chapter_id": "ch01"})
    role = Role(
        "writer",
        (),
        lambda _: "prompt",
        output_schema={"type": "object", "properties": {"summary": {"type": "string"}}},
        output_handler=lambda _, data: NodeResult("done", note=data["summary"]),
    )
    claude = AsyncMock(return_value=NodeResult("done", note="ok"))
    call = AsyncMock(return_value={"summary": "ok", "draft": "text", "references": ""})
    target = tmp_path / "manuscript/ch01/draft.html"
    models = {"writer": Resolved(Choice("codex", "x"), "only", None)}
    route = RoutedExecutor(claude, models, call)
    assert asyncio.run(route(ctx, role)).note == "ok"
    assert target.read_text() == "text"
    claude.assert_not_called()
    assert asyncio.run(RoutedExecutor(claude, {}, call)(ctx, role)).note == "ok"
    call.return_value = {"summary": "bad", "draft": "bad", "references": "", "path": "../book.json"}
    assert asyncio.run(route(ctx, role)).outcome == "error"
    assert target.read_text() == "text"
    call.side_effect = asyncio.CancelledError()
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(route(ctx, role))
    assert target.read_text() == "text"


def test_review_rejects_writes(tmp_path):
    ctx = Mock(project_root=tmp_path)
    role = Role(
        "revision_content_reviewer",
        (),
        lambda _: "prompt",
        output_schema={"type": "object", "properties": {"errors": {"type": "array"}}},
        output_handler=lambda _, data: NodeResult("done"),
    )
    call = AsyncMock(return_value={"errors": [], "draft": "bad"})
    route = RoutedExecutor(
        AsyncMock(), {"content_reviewer": Resolved(Choice("codex", "x"), "only", None)}, call
    )
    assert asyncio.run(route(ctx, role)).outcome == "error"
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("cancel", [False, True])
def test_turn_records_usage_without_output(tmp_path, monkeypatch, cancel):
    from contextlib import asynccontextmanager
    from unittest.mock import create_autospec

    from openai_codex.async_client import AsyncCodexClient
    from openai_codex.models import ItemCompletedNotification
    from openai_codex.types import (
        AskForApproval,
        Notification,
        SandboxPolicy,
        ThreadTokenUsageUpdatedNotification,
        TurnCompletedNotification,
    )

    from evertome.contracts import telemetry as semconv
    from evertome.generation.adapters.codex import executor

    server = create_autospec(AsyncCodexClient, instance=True)
    server.thread_start.return_value = Mock(
        model="id",
        model_provider="openai",
        sandbox=SandboxPolicy.model_validate({"type": "readOnly"}),
        approval_policy=AskForApproval.model_validate("never"),
        thread=Mock(id="t"),
        reasoning_effort=None,
    )
    server.turn_start.return_value = Mock(turn=Mock(id="one"))
    tokens = dict(
        inputTokens=10, outputTokens=7, cachedInputTokens=4, reasoningOutputTokens=1, totalTokens=17
    )
    usage = ThreadTokenUsageUpdatedNotification.model_validate(
        dict(threadId="t", turnId="one", tokenUsage=dict(total=tokens, last=tokens))
    )
    item = ItemCompletedNotification.model_validate(
        dict(
            threadId="t",
            turnId="one",
            completedAtMs=1,
            item=dict(id="msg", type="agentMessage", text='{"draft":"private"}'),
        )
    )
    done = TurnCompletedNotification.model_validate(
        dict(threadId="t", turn=dict(id="one", status="completed", items=[]))
    )
    server.next_turn_notification.side_effect = [
        Notification("thread/tokenUsage/updated", usage),
        Notification("item/completed", item),
        asyncio.CancelledError() if cancel else Notification("turn/completed", done),
    ]

    @asynccontextmanager
    async def connect():
        yield server

    monkeypatch.setattr(executor, "connect", connect)
    ctx = Mock(project_root=tmp_path)
    attrs = {}
    ctx.span.set_attributes.side_effect = attrs.update
    resolved = Resolved(Choice("codex", "family", effort="high"), "id", None)
    schema = {"type": "object"}
    coro = executor.turn(ctx, resolved, "private", schema)
    if cancel:
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(coro)
        server.turn_interrupt.assert_awaited_once_with("t", "one")
    else:
        assert asyncio.run(coro) == {"draft": "private"}
    params = server.thread_start.call_args.args[0].model_dump(mode="json", by_alias=True)
    assert (
        params["sandbox"] == "read-only"
        and params["approvalPolicy"] == "never"
        and params["ephemeral"]
    )
    server.turn_start.assert_awaited_once_with(
        "t", "private", {"effort": "high", "outputSchema": schema}
    )
    assert attrs[semconv.INPUT_TOKENS] == 10 and attrs[semconv.RESPONSE_MODEL] == "id"
    assert attrs[semconv.CACHE_READ_TOKENS] == 4 and attrs[semconv.OUTPUT_TOKENS] == 7
    assert "private" not in repr(attrs)


@pytest.mark.parametrize("changed", ["model", "network", "approval"])
async def test_thread_must_confirm_model_and_permissions(tmp_path, monkeypatch, changed):
    from contextlib import asynccontextmanager

    from openai_codex.types import AskForApproval, SandboxPolicy

    from evertome.generation.adapters.codex import executor

    server = AsyncMock()
    server.thread_start.return_value = Mock(
        model="other" if changed == "model" else "id",
        model_provider="openai",
        sandbox=SandboxPolicy.model_validate(
            {"type": "readOnly", "networkAccess": changed == "network"}
        ),
        approval_policy=AskForApproval.model_validate(
            "on-request" if changed == "approval" else "never"
        ),
    )

    @asynccontextmanager
    async def connect():
        yield server

    monkeypatch.setattr(executor, "connect", connect)
    with pytest.raises(executor.CodexError):
        await executor.turn(
            Mock(project_root=tmp_path), Resolved(Choice("codex", "x"), "id", None), "private", {}
        )
    server.turn_start.assert_not_called()
