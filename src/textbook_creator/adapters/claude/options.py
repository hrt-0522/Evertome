"""役の定義から、Agent SDK の ClaudeAgentOptions を作る。"""

from typing import Any

from claude_agent_sdk import ClaudeAgentOptions

from textbook_creator.workflow.model import NodeContext, Role

# CLI から受け取る 1 通（1 行の JSON）の大きさの上限。SDK の既定は 1MB で、図の PNG を Read で
# 開いた結果がこれを超えてセッションが落ちていた（CLIJSONDecodeError）。PNG 1 枚は数 MB なので、
# 余裕をみて 20MB にする。上限そのものは、壊れた出力でメモリを食いつぶさないための歯止めとして残す
MAX_MESSAGE_BYTES = 20 * 1024 * 1024


def build_options(
    role: Role, node_context: NodeContext, hooks: dict[str, Any]
) -> ClaudeAgentOptions:
    options = ClaudeAgentOptions(
        allowed_tools=list(role.allowed_tools),
        permission_mode=role.permission_mode,  # type: ignore[arg-type]
        setting_sources=list(role.setting_sources),  # type: ignore[arg-type]
        # スキルは名前で並べる。空の一覧は「スキルなし」（SDK が一覧から消す）
        skills=list(role.skills),
        cwd=node_context.project_root,
        max_turns=role.max_turns,
        max_budget_usd=role.max_budget_usd,
        hooks=hooks,  # type: ignore[arg-type]
        max_buffer_size=MAX_MESSAGE_BYTES,
    )
    if role.model is not None:
        options.model = role.model
    sandbox = role.sandbox_for(node_context)
    if sandbox is not None:
        options.sandbox = sandbox  # type: ignore[assignment]
    if role.env:
        options.env = dict(role.env)
    if role.output_schema is not None:
        options.output_format = {"type": "json_schema", "schema": role.output_schema}
    return options
