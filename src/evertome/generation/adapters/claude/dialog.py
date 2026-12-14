"""対話の 1 ターン（要件定義とチャット欄）を Claude Agent SDK で動かす。

domain/ports.py の AgentDialog の実装。DialogRequest を ClaudeAgentOptions に組み替えて、
run_session で動かす。画面の対話は人に聞き返さず（dontAsk）、設定ファイルも読まない。

仕事のトレースの中（application/jobs.py が今のスパンにした頭のスパンがある。#376）なら、
ループのノードと同じ形のスパン（invoke_agent・execute_tool・chat）を、その子に書く。
"""

import os
from dataclasses import replace
from pathlib import Path

from claude_agent_sdk import AgentDefinition, ClaudeAgentOptions

from evertome.contracts import telemetry as semconv
from evertome.generation.adapters.claude.executor import record_session
from evertome.generation.adapters.claude.hooks import ToolHooks
from evertome.generation.adapters.claude.options import MAX_MESSAGE_BYTES
from evertome.generation.adapters.claude.session import SessionOutcome, SessionRunner, run_session
from evertome.generation.domain.ports import DialogReply, DialogRequest
from evertome.workflow.tracing import Span, current_span


def dialog_options(request: DialogRequest) -> ClaudeAgentOptions:
    agents = {
        name: AgentDefinition(
            description=agent.description,
            prompt=agent.prompt,
            tools=list(agent.tools),
            model=agent.model,
        )
        for name, agent in request.subagents.items()
    }
    return ClaudeAgentOptions(
        system_prompt=request.system_prompt,
        allowed_tools=list(request.allowed_tools),
        agents=agents or None,
        permission_mode="dontAsk",
        setting_sources=[],
        model=request.model,
        max_turns=request.max_turns,
        cwd=str(request.cwd),
        add_dirs=[str(directory) for directory in request.add_dirs],
        output_format={"type": "json_schema", "schema": request.output_schema},
        max_buffer_size=MAX_MESSAGE_BYTES,
    )


class ClaudeDialog:
    def __init__(self, session_runner: SessionRunner = run_session) -> None:
        self.session_runner = session_runner

    async def __call__(self, prompt: str, request: DialogRequest, log_path: Path) -> DialogReply:
        parent = current_span.get()
        if parent is None:
            outcome = await self.session_runner(prompt, dialog_options(request), log_path)
        else:
            outcome = await self.traced(parent, prompt, request, log_path)
        if outcome.status == "unauthenticated":
            # 画面には、ログインを入れ直すよう、はっきり出す（error_message は login.py の知らせ）
            return DialogReply(status="error", error_message=outcome.error_message)
        return DialogReply(
            status=outcome.status,
            structured_output=outcome.structured_output,
            error_message=outcome.error_message,
            subtype=outcome.subtype,
        )

    async def traced(
        self, parent: Span, prompt: str, request: DialogRequest, log_path: Path
    ) -> SessionOutcome:
        """エージェントのスパンを開き、道具のスパンはフックで、モデルの往復は終わってから書く。"""
        tracer = parent.tracer
        span = tracer.start_span(
            f"{semconv.OPERATION_AGENT} {request.agent_name}",
            semconv.KIND_AGENT,
            parent=parent,
            attributes={
                semconv.OPERATION_NAME: semconv.OPERATION_AGENT,
                semconv.PROVIDER_NAME: semconv.PROVIDER_ANTHROPIC,
                semconv.AGENT_NAME: request.agent_name,
                # トレースの置き場からの場所（実行のトレースと同じく、ログを開けるように）
                semconv.SESSION_LOG: os.path.relpath(log_path, tracer.run_dir),
            },
        )
        hooks = ToolHooks(request.cwd, [], request.agent_name, tracer, span)
        options = replace(dialog_options(request), hooks=hooks.as_options_hooks())
        try:
            outcome = await self.session_runner(prompt, options, log_path)
        except BaseException:
            hooks.close_leftovers()
            span.end("error", error_type="session_error")
            raise
        hooks.close_leftovers()
        record_session(span, request.agent_name, request.model, outcome, hooks)
        if outcome.status == "ok":
            span.end("ok")
        else:
            span.end("error", error_type=outcome.subtype or outcome.status)
        return outcome
