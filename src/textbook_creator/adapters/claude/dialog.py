"""対話の 1 ターン（要件定義とチャット欄）を Claude Agent SDK で動かす。

domain/ports.py の AgentDialog の実装。DialogRequest を ClaudeAgentOptions に組み替えて、
run_session で動かす。画面の対話は人に聞き返さず（dontAsk）、設定ファイルも読まない。
"""

from pathlib import Path

from claude_agent_sdk import AgentDefinition, ClaudeAgentOptions

from textbook_creator.adapters.claude.options import MAX_MESSAGE_BYTES
from textbook_creator.adapters.claude.session import SessionRunner, run_session
from textbook_creator.domain.ports import DialogReply, DialogRequest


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
        outcome = await self.session_runner(prompt, dialog_options(request), log_path)
        if outcome.status == "unauthenticated":
            # 画面には、ログインを入れ直すよう、はっきり出す（error_message は login.py の知らせ）
            return DialogReply(status="error", error_message=outcome.error_message)
        return DialogReply(
            status=outcome.status,
            structured_output=outcome.structured_output,
            error_message=outcome.error_message,
            subtype=outcome.subtype,
        )
