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
