"""エージェントのノードを 1 回動かす（実行器から呼ばれる）。

役の設定でセッションを動かし、次を確かめて結果の札を決める。
- 利用枠の上限 → RateLimited を投げる（待つのは実行器）
- ネットにつながらない → つながるまで待つ RateLimited を投げる（試行に数えない）
- ログインが使えない → 人の対応待ちの RateLimited を投げる（試行に数えず、止めずに待って通知する。
  画面でトークンを入れ直せば、次に確かめたときに続きから動く）
- 守るファイルが変わった → violated（フックで止められなかった書き換え）
- セッションのエラー → error
- 設定したスキルが読み込まれていない → error（skill.missing）
- 必須のスキルが使われていない → 警告（skill.unused）。札は変えない
- 構造化した出力がある役 → 出力を受け取る関数が札を決める

利用枠の上限で待ったあと、実行器は同じノードを同じスパンでもう一度動かす。そのときは
- 前の回のログを残すため、ログを別のファイルにする（<ノード>-<スパン>-2.jsonl …）
- 前の回が途中まで作業してファイルを変えているので、そのことと前の回のログの場所を、
  プロンプトの最後に書き足す（知らせないと、やり直した回が前の回の変更を自分の作業と取り違える）
"""

from pathlib import Path

from evertome.common.files import changed_stamps, file_stamps
from evertome.contracts import telemetry as semconv
from evertome.generation.adapters.claude.hooks import ToolHooks
from evertome.generation.adapters.claude.options import build_options
from evertome.generation.adapters.claude.session import SessionOutcome, SessionRunner, run_session
from evertome.generation.adapters.claude.skills import (
    missing_at_start,
    missing_on_disk,
    unused_after,
)
from evertome.generation.adapters.claude.usage import usage_attributes
from evertome.generation.domain.evidence import invocation
from evertome.generation.domain.node_notes import note, noted
from evertome.workflow.model import NodeContext, NodeResult, Registry, Role, as_node_result
from evertome.workflow.runtime.limits import NETWORK, RateLimited
from evertome.workflow.tracing import Span

# ログインが使えないとき、確かめ直す間隔（入れ直してから動き出すまでの最長の待ち）
LOGIN_RETRY_SECONDS = 600


def session_log_paths(node_context: NodeContext, label: str) -> tuple[Path, list[Path]]:
    """この回のログの置き場所と、同じスパンの前の回のログ（利用枠の上限で止まった回）。"""
    first = node_context.session_log_path(label)
    previous: list[Path] = []
    path, number = first, 1
    while path.exists():
        previous.append(path)
        number += 1
        path = first.with_name(f"{label}-{number}.jsonl")
    return path, previous


def retry_note(previous: list[Path]) -> str:
    logs = "\n".join(f"- {path}" for path in previous)
    return (
        "\n\n## この作業はやり直しです\n\n"
        f"前の回（{len(previous)} 回）が利用枠の上限で途中で止まったので、"
        "同じ作業を最初から頼んでいます。"
        "前の回が入れた変更は、ファイルにそのまま残っています。"
        "ファイルに入っている変更を、この回の自分の作業と思い込まないでください。"
        "すでに入っている変更は、今のファイルを読んで、頼まれたとおりかを確かめてから"
        "済んだものとして扱います。前の回が何をしたかは、次のセッションのログ"
        "（JSON Lines。Edit・Write の呼び出しを Grep で探す）で確かめられます。\n\n" + logs
    )


class AgentNodeExecutor:
    def __init__(self, project_root: Path, session_runner: SessionRunner = run_session) -> None:
        self.project_root = project_root.resolve()
        self.session_runner = session_runner

    def preflight(self, registry: Registry, graph_names: list[str]) -> list[str]:
        role_names = sorted(
            {
                node.role
                for name in graph_names
                for node in registry.graphs[name].nodes
                if node.kind == "agent" and node.role
            }
        )
        return missing_on_disk(self.project_root, registry, role_names)

    async def __call__(self, node_context: NodeContext, role: Role) -> NodeResult:
        span = node_context.span
        protected = role.protected_paths(node_context) if role.protected_paths else []
        hooks = ToolHooks(node_context.project_root, protected, role.name, span.tracer, span)
        options = build_options(role, node_context, hooks.as_options_hooks())
        log_path, previous_logs = session_log_paths(
            node_context, f"{node_context.node_id}-{span.span_id}"
        )
        span.set_attributes(
            {
                semconv.SESSION_LOG: str(log_path.relative_to(node_context.run_dir)),
                semconv.SKILLS_CONFIGURED: list(role.skills),
            }
        )
        prompt = role.prompt(node_context)
        if previous_logs:
            span.add_event(
                semconv.EVENT_SESSION_RETRY,
                {
                    "previous_logs": [
                        str(path.relative_to(node_context.run_dir)) for path in previous_logs
                    ]
                },
            )
            prompt += retry_note(previous_logs)
        # 人が画面で書き換えるファイルは、変わっていても違反にしない（#43）
        shared = role.shared_paths(node_context) if role.shared_paths else []
        stamps_before = file_stamps(protected, excluding=shared)
        try:
            outcome = await self.session_runner(prompt, options, log_path)
        finally:
            hooks.close_leftovers()
        record_session(span, role.name, role.model, outcome, hooks)
        span.set_attributes(
            invocation(
                "claude-agent-sdk" if self.session_runner is run_session else "substitute",
                prompt,
                outcome.structured_output,
            )
        )

        if outcome.status == "unauthenticated":
            raise RateLimited(
                outcome.error_message or "ログインが使えません",
                limit_type="login",
                retry_after_seconds=LOGIN_RETRY_SECONDS,
                needs_person=True,
            )
        if outcome.status == "error" and outcome.limit_type == NETWORK:
            raise RateLimited(outcome.error_message or "つながらない", limit_type=NETWORK)
        if outcome.status == "unavailable":
            raise RateLimited(
                outcome.error_message or outcome.result_text or "利用枠の上限",
                outcome.limit_resets_at,
                outcome.limit_type,
            )
        changed = changed_stamps(stamps_before, file_stamps(protected, excluding=shared))
        if changed:
            names = [relative_name(name, node_context.project_root) for name in changed[:5]]
            violation = (
                note("protected_changed_more", files=names, more=len(changed) - 5)
                if len(changed) > 5
                else note("protected_changed", files=names)
            )
            span.add_event(semconv.EVENT_VIOLATION, {"reason": violation.text()})
            return NodeResult("violated", **violation.result())
        if outcome.status == "error":
            attributes = {semconv.ERROR_TYPE: outcome.subtype or "session_error"}
            if outcome.error_message:  # セッションが返した文はそのまま
                return NodeResult("error", attributes=attributes, note=outcome.error_message[:300])
            return NodeResult("error", attributes=attributes, **noted("session_error"))

        loaded = (outcome.init or {}).get("skills")
        missing = missing_at_start(role.skills, loaded)
        if missing:
            span.add_event(semconv.EVENT_SKILL_MISSING, {"skills": missing})
            return NodeResult("error", **noted("skills_missing", skills=missing))
        unused = unused_after(role.required_skills, hooks.skills_used)
        if unused:
            span.add_event(semconv.EVENT_SKILL_UNUSED, {"skills": unused})

        if role.output_schema is not None:
            if outcome.structured_output is None or role.output_handler is None:
                return NodeResult("error", **noted("output_missing"))
            return as_node_result(role.output_handler(node_context, outcome.structured_output))
        return NodeResult("done", note=(outcome.result_text or "")[:300])


def record_session(
    span: Span, agent_name: str, model: str | None, outcome: SessionOutcome, hooks: ToolHooks
) -> None:
    """セッションの結果を、エージェントのスパンとモデルのターンのスパンに書く。
    ループのノードと、画面の対話（adapters/claude/dialog.py。#376）で同じ形にする。"""
    init = outcome.init or {}
    attributes = {
        semconv.CONVERSATION_ID: outcome.session_id or "",
        semconv.REQUEST_MODEL: model or init.get("model", ""),
        semconv.RESPONSE_MODEL: outcome.models[0] if outcome.models else "",
        semconv.COST_USD: outcome.cost_usd or 0.0,
        semconv.NUM_TURNS: outcome.num_turns,
        semconv.SKILLS_LOADED: list(init.get("skills") or []),
        semconv.TOOLS_LOADED: list(init.get("tools") or []),
        semconv.PERMISSION_MODE: init.get("permissionMode", ""),
        semconv.SKILLS_USED: list(hooks.skills_used),
        "graphloop.session_status": outcome.status,
        **usage_attributes(outcome.usage),
    }
    if outcome.api_error_status is not None:
        attributes["graphloop.api_error_status"] = outcome.api_error_status
    span.set_attributes(attributes)

    boundary = outcome.started_at
    for turn in sorted(outcome.turns, key=lambda item: item.first_seen):
        earlier_tool_ends = [time for time in hooks.tool_end_times if time <= turn.first_seen]
        start = max([boundary, *earlier_tool_ends])
        chat = span.tracer.start_span(
            f"chat {turn.model}",
            semconv.KIND_CHAT,
            parent=span,
            attributes={
                semconv.OPERATION_NAME: semconv.OPERATION_CHAT,
                semconv.PROVIDER_NAME: semconv.PROVIDER_ANTHROPIC,
                semconv.AGENT_NAME: agent_name,
                semconv.RESPONSE_MODEL: turn.model,
                semconv.CONVERSATION_ID: outcome.session_id or "",
                **usage_attributes(turn.usage),
            },
            start_time=start,
        )
        chat.end("ok", end_time=turn.last_seen)
        boundary = turn.last_seen


def relative_name(name: str, root: Path) -> str:
    path = Path(name)
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else name
