from pathlib import Path

from evertome.contracts import telemetry as semconv
from evertome.generation.adapters.claude.dialog import dialog_options
from evertome.generation.adapters.claude.options import MAX_MESSAGE_BYTES, build_options
from evertome.generation.domain.ports import DialogRequest
from evertome.workflow.model import NodeContext, Role
from evertome.workflow.tracing import Tracer

SDK_DEFAULT_BYTES = 1024 * 1024


def test_agent_sessions_accept_messages_larger_than_sdk_default(tmp_path: Path):
    """図の PNG を Read で開いた結果（数 MB）で、セッションが落ちないこと。"""
    tracer = Tracer(tmp_path / "run", "run-1")
    node_context = NodeContext(
        run_id="run-1",
        graph_name="chapter",
        node_id="writer",
        context={},
        project_root=tmp_path,
        run_dir=tmp_path / "run",
        span=tracer.start_span("invoke_agent writer", semconv.KIND_AGENT),
    )
    role = Role(name="writer", allowed_tools=("Read",), prompt=lambda context: "書く")

    options = build_options(role, node_context, hooks={})

    assert options.max_buffer_size == MAX_MESSAGE_BYTES
    assert MAX_MESSAGE_BYTES >= 20 * SDK_DEFAULT_BYTES


def test_dialog_sessions_accept_messages_larger_than_sdk_default(tmp_path: Path):
    request = DialogRequest(
        system_prompt="",
        allowed_tools=["Read"],
        model=None,
        max_turns=1,
        cwd=tmp_path,
        output_schema={"type": "object"},
    )

    assert dialog_options(request).max_buffer_size == MAX_MESSAGE_BYTES
