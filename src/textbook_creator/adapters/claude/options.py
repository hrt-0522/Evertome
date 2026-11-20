"""役の定義から、Agent SDK の ClaudeAgentOptions を作る。"""

from typing import Any

from claude_agent_sdk import ClaudeAgentOptions

from textbook_creator.workflow.model import NodeContext, Role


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
    )
    if role.model is not None:
        options.model = role.model
    if role.sandbox is not None:
        options.sandbox = role.sandbox  # type: ignore[assignment]
    if role.env:
        options.env = dict(role.env)
    if role.output_schema is not None:
        options.output_format = {"type": "json_schema", "schema": role.output_schema}
    return options
