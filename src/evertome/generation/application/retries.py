"""エージェントのセッションのエラーが続いたときの試し直し（実行・仕上げ・修正で共通）。"""

from typing import Any

from evertome.generation.domain.node_notes import Note, from_stored, note, noted
from evertome.workflow import NodeContext, NodeResult

MAX_ERROR_STREAK = 3  # セッションのエラーが続いたときに試し直す回数


SESSION_ERROR = note("session_gave_up")
SESSION_ERROR_NOTE = SESSION_ERROR.text()


def error_streak(node_context: NodeContext) -> NodeResult:
    """セッションのエラーを数える。続けば、この試行を不合格にする。"""
    streak = int(node_context.context.get("error_streak", 0)) + 1
    if streak > MAX_ERROR_STREAK:
        return NodeResult("give_up", updates=failure(SESSION_ERROR), **SESSION_ERROR.result())
    return NodeResult(
        "retry", updates={"error_streak": streak}, **noted("session_retry", streak=streak)
    )


def failure(reason: Note) -> dict[str, Any]:
    """試行を落とす理由を文脈に入れる（章のメモ・修正項目の記録が使う）。"""
    return {"failure_reason": reason.text(), "failure_note": reason.stored()}


def failure_of(context: dict[str, Any]) -> "Note | str":
    """文脈に入った、試行を落とす理由（決まった文ならメモ、検査の指摘なら文のまま）。"""
    return from_stored(context.get("failure_note")) or context.get("failure_reason") or ""


NO_FAILURE: dict[str, Any] = {"failure_reason": None, "failure_note": None}
