"""道具を使う前後のフック：役の取り決めを守らせ、道具のスパンを作る。

PreToolUse で、守るファイルへの書き込みを「書く前に」止める。止めなかった道具は
スパンを開き、PostToolUse（失敗なら PostToolUseFailure）で閉じる。
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

from claude_agent_sdk import HookCallback, HookContext, HookMatcher

from evertome.common.files import now_iso
from evertome.contracts import telemetry as semconv
from evertome.workflow.tracing import Span, Tracer

# ファイルを書き換える道具と、その入力でパスが入っている項目
FILE_WRITING_TOOLS = {
    "Write": "file_path",
    "Edit": "file_path",
    "MultiEdit": "file_path",
    "NotebookEdit": "notebook_path",
}

SPACES = " \t\u3000"
KEEP_SPACE = (
    "直す前の文字列の末尾にある空白かタブが、書き換えると消えます。"
    "空白やタブのあとの文字まで含めて、もう一度書き換えてください"
)


def deny(reason: str) -> dict[str, Any]:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def is_inside(path: Path, protected: Path) -> bool:
    return path == protected or protected in path.parents


def lost_trailing_space(tool_name: str, tool_input: dict[str, Any]) -> bool:
    """書き換えで、直す前の文字列の末尾にあった空白やタブが消えるか。

    モデルは書き換えたあとの文字列の末尾の空白を落とすことがあり、表の区切りや語の間がつながる
    （実際の本の記録では 12 回中 12 回）。文字列をまるごと消す直しは、わざとなので止めない。
    """

    def tail(text: str) -> str:
        return text[len(text.rstrip(SPACES)) :]

    edits = tool_input.get("edits") if tool_name == "MultiEdit" else [tool_input]
    if tool_name not in ("Edit", "MultiEdit") or not isinstance(edits, list):
        return False
    pairs = [(str(e.get("old_string", "")), str(e.get("new_string", ""))) for e in edits]
    return any(tail(old) and new and tail(new) != tail(old) for old, new in pairs)


def skill_name_of(tool_input: dict[str, Any]) -> str | None:
    for key in ("skill", "name", "command"):
        value = tool_input.get(key)
        if isinstance(value, str) and value:
            return value
    return None


@dataclass
class ToolHooks:
    project_root: Path
    protected_paths: list[Path]
    role_name: str
    tracer: Tracer
    agent_span: Span
    open_tool_spans: dict[str, Span] = field(default_factory=dict)
    denied: list[dict[str, Any]] = field(default_factory=list)
    skills_used: list[str] = field(default_factory=list)
    tool_end_times: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.resolved_protected = [path.resolve() for path in self.protected_paths]

    def violation(self, tool_name: str, tool_input: dict[str, Any]) -> str | None:
        """守るファイルに触れるなら、その理由を返す。"""
        rule = "（ループの取り決め）"
        if tool_name in FILE_WRITING_TOOLS:
            raw_path = str(tool_input.get(FILE_WRITING_TOOLS[tool_name], ""))
            target = (self.project_root / raw_path).resolve()
            for protected in self.resolved_protected:
                if is_inside(target, protected):
                    shown = self.display_path(protected)
                    return f"{self.role_name}は {shown} を書き換えられません{rule}"
        if tool_name == "Bash":
            # python3 -c などで書き換える抜け道をふさぐ。名前が出てくるだけで止める
            command = str(tool_input.get("command", ""))
            for protected in self.resolved_protected:
                if protected.name and protected.name in command:
                    name = protected.name
                    return f"{self.role_name}はコマンドで {name} に触れられません{rule}"
        return None

    def display_path(self, path: Path) -> Path:
        root = self.project_root.resolve()
        return path.relative_to(root) if is_inside(path, root) else path

    async def pre_tool_use(
        self, input_data: dict[str, Any], tool_use_id: str | None, context: HookContext
    ) -> dict[str, Any]:
        tool_name = str(input_data.get("tool_name", ""))
        tool_input = dict(input_data.get("tool_input") or {})
        call_id = str(input_data.get("tool_use_id") or tool_use_id or "")
        attributes = {
            semconv.OPERATION_NAME: semconv.OPERATION_TOOL,
            semconv.TOOL_NAME: tool_name,
            semconv.TOOL_CALL_ID: call_id,
            semconv.AGENT_NAME: self.role_name,
        }
        if tool_name == "Skill" and (skill := skill_name_of(tool_input)):
            attributes[semconv.SKILL_NAME] = skill
            self.skills_used.append(skill)

        reason = self.violation(tool_name, tool_input)
        if reason is None and lost_trailing_space(tool_name, tool_input):
            reason = KEEP_SPACE
        if reason is not None:
            span = self.tracer.start_span(
                f"execute_tool {tool_name}",
                semconv.KIND_TOOL,
                self.agent_span,
                attributes,
            )
            span.add_event(semconv.EVENT_GUARD_DENIED, {"reason": reason})
            span.end("denied")
            self.agent_span.add_event(
                semconv.EVENT_GUARD_DENIED, {"tool": tool_name, "reason": reason}
            )
            self.denied.append({"tool": tool_name, "reason": reason})
            return deny(reason)

        self.open_tool_spans[call_id] = self.tracer.start_span(
            f"execute_tool {tool_name}", semconv.KIND_TOOL, self.agent_span, attributes
        )
        return {}

    async def post_tool_use(
        self, input_data: dict[str, Any], tool_use_id: str | None, context: HookContext
    ) -> dict[str, Any]:
        self.close_tool_span(input_data, tool_use_id, "ok")
        return {}

    async def post_tool_use_failure(
        self, input_data: dict[str, Any], tool_use_id: str | None, context: HookContext
    ) -> dict[str, Any]:
        self.close_tool_span(input_data, tool_use_id, "error", str(input_data.get("error")))
        return {}

    def close_tool_span(
        self,
        input_data: dict[str, Any],
        tool_use_id: str | None,
        status: str,
        error: str | None = None,
    ) -> None:
        call_id = str(input_data.get("tool_use_id") or tool_use_id or "")
        span = self.open_tool_spans.pop(call_id, None)
        if span is not None:
            span.end(status, error_type=error[:200] if error else None)  # type: ignore[arg-type]
        self.tool_end_times.append(now_iso())

    def close_leftovers(self) -> None:
        """終了を知らせるフックが来なかった道具（打ち切りなど）を閉じる。"""
        for span in list(self.open_tool_spans.values()):
            span.end("interrupted")
        self.open_tool_spans.clear()

    def as_options_hooks(self) -> dict[str, list[HookMatcher]]:
        # SDK のフックの型は、受け取る値も返す値も TypedDict。ここのフックは同じ中身を dict として
        # 読み書きしているので、SDK に渡すところで型だけを合わせる
        def callback(hook: Any) -> HookCallback:
            return cast(HookCallback, hook)

        return {
            "PreToolUse": [HookMatcher(matcher=None, hooks=[callback(self.pre_tool_use)])],
            "PostToolUse": [HookMatcher(matcher=None, hooks=[callback(self.post_tool_use)])],
            "PostToolUseFailure": [
                HookMatcher(matcher=None, hooks=[callback(self.post_tool_use_failure)])
            ],
        }
