import dataclasses
import json
from pathlib import Path

import pytest

from evertome.contracts import telemetry as semconv
from evertome.generation.adapters.claude import AgentNodeExecutor, SessionOutcome
from evertome.generation.adapters.claude.session import ModelTurn
from evertome.workflow.model import NodeContext, NodeResult, Registry, Role
from evertome.workflow.runtime import RateLimited
from evertome.workflow.tracing import Tracer


def make_context(tmp_path: Path) -> NodeContext:
    tracer = Tracer(tmp_path / "run", "run-1")
    span = tracer.start_span("invoke_agent writer", semconv.KIND_AGENT)
    return NodeContext(
        run_id="run-1",
        graph_name="chapter",
        node_id="writer",
        context={"chapter_id": "ch24"},
        project_root=tmp_path,
        run_dir=tmp_path / "run",
        span=span,
    )


def outcome(log_path: Path, **overrides) -> SessionOutcome:
    values = dict(
        status="ok",
        log_path=log_path,
        started_at="2026-11-07T01:00:00.000+00:00",
        ended_at="2026-11-07T01:01:00.000+00:00",
        result_text="書いた",
        session_id="s-1",
        num_turns=3,
        cost_usd=0.9,
        usage={
            "input_tokens": 26,
            "cache_read_input_tokens": 746386,
            "output_tokens": 11627,
        },
        models=["claude-opus-5-5"],
        init={
            "skills": ["chapter-workflow"],
            "tools": ["Read"],
            "permissionMode": "dontAsk",
        },
        turns=[
            ModelTurn(
                "m1",
                "claude-opus-5-5",
                "2026-11-07T01:00:10.000+00:00",
                "2026-11-07T01:00:20.000+00:00",
                {"output_tokens": 5},
            )
        ],
    )
    values.update(overrides)
    return SessionOutcome(**values)


def writer_role(tmp_path: Path, **overrides) -> Role:
    values = dict(
        name="writer",
        allowed_tools=("Read", "Write"),
        prompt=lambda node_context: f"{node_context.context['chapter_id']} を書く",
        skills=("chapter-workflow",),
        required_skills=("chapter-workflow",),
        protected_paths=lambda node_context: [tmp_path / "review.md"],
    )
    values.update(overrides)
    return Role(**values)


def read_spans(tmp_path):
    lines = (tmp_path / "run" / "spans.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


async def test_done_records_usage_tools_and_chat_spans(tmp_path):
    seen = {}

    async def fake_session(prompt, options, log_path):
        seen["prompt"], seen["options"] = prompt, options
        pre = options.hooks["PreToolUse"][0].hooks[0]
        post = options.hooks["PostToolUse"][0].hooks[0]
        tool = {"tool_name": "Skill", "tool_input": {"skill": "chapter-workflow"}}
        await pre({**tool, "tool_use_id": "t1"}, "t1", None)
        await post({**tool, "tool_use_id": "t1"}, "t1", None)
        return outcome(log_path)

    node_context = make_context(tmp_path)
    result = await AgentNodeExecutor(tmp_path, fake_session)(node_context, writer_role(tmp_path))
    node_context.span.end()

    assert result.outcome == "done"
    assert seen["prompt"] == "ch24 を書く"
    assert seen["options"].skills == ["chapter-workflow"]
    assert seen["options"].permission_mode == "dontAsk"
    spans = {span["name"]: span for span in read_spans(tmp_path)}
    agent = spans["invoke_agent writer"]["attributes"]
    assert agent[semconv.INPUT_TOKENS] == 746412
    assert agent[semconv.SKILLS_USED] == ["chapter-workflow"]
    assert spans["execute_tool Skill"]["attributes"][semconv.SKILL_NAME] == "chapter-workflow"
    assert spans["chat claude-opus-5-5"]["end_time"] == "2026-11-07T01:00:20.000+00:00"


async def test_protected_write_is_denied_by_hook(tmp_path):
    async def fake_session(prompt, options, log_path):
        pre = options.hooks["PreToolUse"][0].hooks[0]
        decision = await pre(
            {"tool_name": "Write", "tool_input": {"file_path": "review.md"}}, "t1", None
        )
        assert decision["hookSpecificOutput"]["permissionDecision"] == "deny"
        bash = await pre(
            {
                "tool_name": "Bash",
                "tool_input": {"command": "python3 -c 'open(\"review.md\")'"},
            },
            "t2",
            None,
        )
        assert bash["hookSpecificOutput"]["permissionDecision"] == "deny"
        return outcome(log_path)

    node_context = make_context(tmp_path)
    await AgentNodeExecutor(tmp_path, fake_session)(node_context, writer_role(tmp_path))
    node_context.span.end()
    denied = [span for span in read_spans(tmp_path) if span["status"] == "denied"]
    assert len(denied) == 2


async def test_write_outside_hooks_is_a_violation(tmp_path):
    (tmp_path / "review.md").write_text("判定: 合格")

    async def fake_session(prompt, options, log_path):
        import os
        import time

        path = tmp_path / "review.md"
        os.utime(path, (time.time() + 10, time.time() + 10))
        return outcome(log_path)

    result = await AgentNodeExecutor(tmp_path, fake_session)(
        make_context(tmp_path), writer_role(tmp_path)
    )
    assert result.outcome == "violated"
    assert "review.md" in result.note  # どのファイルが変わったかを書く（#43）


async def test_files_the_human_edits_on_the_screen_are_not_a_violation(tmp_path):
    """人が画面で書き換えるファイル（例：book.json）は、セッションの途中に変わっても違反にしない。

    書き込みをフックで止めるのは今までどおり（守るファイルには入れたまま）。
    """
    shared = tmp_path / "shared"
    shared.mkdir()
    (shared / "items.json").write_text("[]")
    (tmp_path / "book.json").write_text("{}")

    async def fake_session(prompt, options, log_path):
        (shared / "items.json").write_text('[{"id": "r0001"}]')  # 人が画面で採用した
        (tmp_path / "book.json").write_text('{"auto_revise": true}')
        return outcome(log_path)

    role = writer_role(
        tmp_path,
        protected_paths=lambda node_context: [
            tmp_path / "review.md",
            shared,
            tmp_path / "book.json",
        ],
        shared_paths=lambda node_context: [shared, tmp_path / "book.json"],
    )
    result = await AgentNodeExecutor(tmp_path, fake_session)(make_context(tmp_path), role)
    assert result.outcome == "done"
    assert role.describe()["shared_paths"].endswith("<lambda>")


async def test_unavailable_raises_rate_limited(tmp_path):
    async def fake_session(prompt, options, log_path):
        return outcome(log_path, status="unavailable", limit_resets_at=1, limit_type="five_hour")

    with pytest.raises(RateLimited) as raised:
        await AgentNodeExecutor(tmp_path, fake_session)(
            make_context(tmp_path), writer_role(tmp_path)
        )
    assert raised.value.limit_type == "five_hour"


async def test_login_failure_waits_for_a_person_instead_of_failing(tmp_path):
    async def fake_session(prompt, options, log_path):
        return outcome(log_path, status="unauthenticated", error_message="ログインが使えません")

    with pytest.raises(RateLimited) as raised:
        await AgentNodeExecutor(tmp_path, fake_session)(
            make_context(tmp_path), writer_role(tmp_path)
        )
    assert raised.value.needs_person and raised.value.limit_type == "login"
    assert raised.value.retry_after_seconds == 600


async def test_retry_after_rate_limit_keeps_the_first_log_and_says_it_is_a_retry(tmp_path):
    """利用枠の上限で待ったあと、実行器は同じスパンでノードをやり直す。前の回のログを残し、
    やり直しであることと前の回のログの場所をプロンプトで伝える。"""
    calls = []

    async def fake_session(prompt, options, log_path):
        calls.append((prompt, log_path))
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(f"{len(calls)} 回目\n")
        if len(calls) == 1:
            return outcome(log_path, status="unavailable", limit_type="five_hour")
        return outcome(log_path)

    node_context = make_context(tmp_path)
    executor = AgentNodeExecutor(tmp_path, session_runner=fake_session)
    role = writer_role(tmp_path)
    with pytest.raises(RateLimited):
        await executor(node_context, role)
    result = await executor(node_context, role)
    assert result.outcome == "done"

    (first_prompt, first_log), (second_prompt, second_log) = calls
    assert first_log != second_log and second_log.name.endswith("-2.jsonl")
    assert first_log.read_text() == "1 回目\n"  # 前の回のログは上書きしない
    assert "やり直し" not in first_prompt
    assert "この作業はやり直しです" in second_prompt and str(first_log) in second_prompt
    node_context.span.end("ok")
    span = next(item for item in read_spans(tmp_path) if item["name"] == "invoke_agent writer")
    assert span["attributes"][semconv.SESSION_LOG].endswith("-2.jsonl")
    assert any(event["name"] == semconv.EVENT_SESSION_RETRY for event in span["events"])


async def test_missing_skill_at_start_is_error(tmp_path):
    async def fake_session(prompt, options, log_path):
        return outcome(log_path, init={"skills": []})

    result = await AgentNodeExecutor(tmp_path, fake_session)(
        make_context(tmp_path), writer_role(tmp_path)
    )
    assert result.outcome == "error" and "chapter-workflow" in result.note


async def test_structured_output_goes_to_handler(tmp_path):
    def handle(node_context, output):
        return NodeResult("done", updates={"verdict": output["errors"]})

    role = writer_role(
        tmp_path,
        skills=(),
        required_skills=(),
        output_schema={"type": "object", "title": "ReviewVerdict"},
        output_handler=handle,
    )

    async def fake_session(prompt, options, log_path):
        assert options.output_format["schema"]["title"] == "ReviewVerdict"
        return outcome(log_path, structured_output={"errors": []}, init={"skills": []})

    result = await AgentNodeExecutor(tmp_path, fake_session)(make_context(tmp_path), role)
    assert result.updates == {"verdict": []}


def test_preflight_reports_missing_skill_files(tmp_path):
    from evertome.workflow.model import Edge, Graph, Node

    registry = Registry()
    registry.add_role(writer_role(tmp_path))
    registry.add_graph(
        Graph(
            "g",
            "1",
            "writer",
            (Node("writer", "agent", ("done",), role="writer"), Node("end", "end")),
            (Edge("writer", "done", "end"),),
        )
    )
    problems = AgentNodeExecutor(tmp_path).preflight(registry, ["g"])
    assert problems and "chapter-workflow" in problems[0]
    skill_dir = tmp_path / ".claude" / "skills" / "chapter-workflow"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text("---\nname: chapter-workflow\n---\n")
    assert AgentNodeExecutor(tmp_path).preflight(registry, ["g"]) == []


async def test_sandbox_and_env_of_the_role_reach_the_session(tmp_path):
    """コードを動かす役は、OS のサンドボックスの中で Bash を使う（#68）。"""
    sandbox = {
        "enabled": True,
        "failIfUnavailable": True,
        "allowUnsandboxedCommands": False,
        "network": {"allowedDomains": ["pypi.org"]},
    }
    role = writer_role(
        tmp_path, skills=(), required_skills=(), sandbox=sandbox, env={"PIP_NO_INPUT": "1"}
    )
    seen = {}

    async def fake_session(prompt, options, log_path):
        seen["sandbox"], seen["env"] = options.sandbox, options.env
        return outcome(log_path, init={"skills": []})

    await AgentNodeExecutor(tmp_path, fake_session)(make_context(tmp_path), role)
    assert seen == {"sandbox": sandbox, "env": {"PIP_NO_INPUT": "1"}}
    assert role.describe()["sandbox"] == {
        "enabled": True,
        "allowed_domains": ["pypi.org"],
        "extra_domains": None,  # 文脈で足すドメインはない（#91）
    }


async def test_roles_without_a_sandbox_do_not_set_one(tmp_path):
    seen = {}

    async def fake_session(prompt, options, log_path):
        seen["sandbox"], seen["env"] = options.sandbox, options.env
        return outcome(log_path, init={"skills": []})

    role = writer_role(tmp_path, skills=(), required_skills=())
    await AgentNodeExecutor(tmp_path, fake_session)(make_context(tmp_path), role)
    assert seen == {"sandbox": None, "env": {}}
    assert role.describe()["sandbox"] is None


async def test_a_dialog_in_a_traced_job_records_agent_tool_and_chat_spans(tmp_path):
    """チャット欄・要件定義の対話（#376）：仕事のトレースの中なら、実行と同じ形のスパンを書く。"""
    from evertome.generation.adapters.claude.dialog import ClaudeDialog
    from evertome.generation.domain.ports import DialogRequest
    from evertome.workflow.tracing import Tracer, span_in_context

    async def fake_session(prompt, options, log_path):
        pre = options.hooks["PreToolUse"][0].hooks[0]
        post = options.hooks["PostToolUse"][0].hooks[0]
        tool = {"tool_name": "Read", "tool_input": {"file_path": "a.md"}}
        await pre({**tool, "tool_use_id": "t1"}, "t1", None)
        await post({**tool, "tool_use_id": "t1"}, "t1", None)
        return outcome(log_path, structured_output={"message": "はい"})

    request = DialogRequest(
        system_prompt="説明役",
        allowed_tools=["Read"],
        model="claude-opus-5-5",
        max_turns=5,
        cwd=tmp_path,
        output_schema={"type": "object"},
        agent_name="chat",
    )
    tracer = Tracer(tmp_path / "run", "job-1")
    root = tracer.start_span("invoke_workflow chat_turn", semconv.KIND_GRAPH, new_trace=True)
    with span_in_context(root):
        reply = await ClaudeDialog(fake_session)("聞く", request, tmp_path / "s.jsonl")
    root.end()
    assert reply.status == "ok" and reply.structured_output == {"message": "はい"}
    spans = {span["name"]: span for span in read_spans(tmp_path)}
    agent = spans["invoke_agent chat"]
    assert agent["parent_span_id"] == root.span_id
    assert agent["attributes"][semconv.AGENT_NAME] == "chat"
    assert agent["attributes"][semconv.INPUT_TOKENS] == 746412
    assert spans["execute_tool Read"]["parent_span_id"] == agent["span_id"]
    assert spans["chat claude-opus-5-5"]["parent_span_id"] == agent["span_id"]


async def test_a_dialog_outside_a_trace_writes_no_spans(tmp_path):
    from evertome.generation.adapters.claude.dialog import ClaudeDialog
    from evertome.generation.domain.ports import DialogRequest

    async def fake_session(prompt, options, log_path):
        assert not options.hooks
        return outcome(log_path)

    request = DialogRequest("説明役", ["Read"], None, 5, tmp_path, {"type": "object"})
    reply = await ClaudeDialog(fake_session)("聞く", request, tmp_path / "s.jsonl")
    assert reply.status == "ok" and not (tmp_path / "run").exists()


async def test_an_unreachable_server_waits_instead_of_counting_an_attempt(tmp_path):
    async def fake_session(prompt, options, log_path):
        return dataclasses.replace(outcome(log_path), status="error", limit_type="network")

    with pytest.raises(RateLimited) as limited:
        await AgentNodeExecutor(tmp_path, fake_session)(
            make_context(tmp_path), writer_role(tmp_path)
        )
    assert limited.value.limit_type == "network"
