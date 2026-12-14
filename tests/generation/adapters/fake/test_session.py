import json
from pathlib import Path

from evertome.contracts import telemetry as semconv
from evertome.generation.adapters.claude import AgentNodeExecutor
from evertome.generation.adapters.fake.session import SimulatedSession
from evertome.workflow.model import NodeContext, Role
from evertome.workflow.tracing import Tracer


def make_context(tmp_path: Path) -> NodeContext:
    tracer = Tracer(tmp_path / "run", "run-1")
    span = tracer.start_span("invoke_agent reviewer", semconv.KIND_AGENT)
    return NodeContext(
        run_id="run-1",
        graph_name="article",
        node_id="review",
        context={},
        project_root=tmp_path,
        run_dir=tmp_path / "run",
        span=span,
    )


def read_spans(tmp_path: Path) -> list[dict]:
    lines = (tmp_path / "run" / "spans.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


async def test_simulated_session_goes_through_the_real_executor(tmp_path):
    role = Role(
        "reviewer",
        ("Read", "Skill"),
        prompt=lambda node_context: "読む",
        skills=("house-style",),
        required_skills=("house-style",),
        output_schema={"title": "Review", "type": "object"},
        output_handler=lambda node_context, output: output["verdict"],
    )
    session = SimulatedSession(
        responder=lambda options, prompt: {"verdict": "approved"},
        seconds_per_step=0,
        seed=1,
    )
    executor = AgentNodeExecutor(tmp_path, session_runner=session)
    node_context = make_context(tmp_path)

    result = await executor(node_context, role)
    node_context.span.end("ok")

    assert result.outcome == "approved"
    attributes = node_context.span.attributes
    assert attributes[semconv.SKILLS_LOADED] == ["house-style"]
    assert attributes[semconv.SKILLS_USED] == ["house-style"]
    assert attributes[semconv.OUTPUT_TOKENS] > 0
    kinds = [span["attributes"][semconv.KIND] for span in read_spans(tmp_path)]
    assert "tool" in kinds and "chat" in kinds
    assert not [e for e in node_context.span.events if e["name"] == "skill.unused"]


async def test_simulated_session_is_stopped_by_protected_paths(tmp_path):
    protected = tmp_path / "topics.json"
    protected.write_text("[]")
    role = Role(
        "writer",
        ("Write",),
        prompt=lambda node_context: "書く",
        protected_paths=lambda node_context: [protected],
    )

    class WritesProtected(SimulatedSession):
        async def tool_call(self, options, tool_name, tool_input, write):
            tool_input = {"file_path": str(protected)}
            await super().tool_call(options, tool_name, tool_input, write)

    executor = AgentNodeExecutor(
        tmp_path, session_runner=WritesProtected(seconds_per_step=0, seed=2)
    )
    node_context = make_context(tmp_path)

    result = await executor(node_context, role)

    assert result.outcome == "done"  # 止めたので、ファイルは変わっていない
    denied = [e for e in node_context.span.events if e["name"] == "guard.denied"]
    assert denied and denied[0]["attributes"]["tool"] == "Write"
