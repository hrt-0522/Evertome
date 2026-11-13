"""エージェントのセッションのエラーが続いたときの試し直し（実行・仕上げ・修正で共通）。"""

from textbook_creator.workflow import NodeContext, NodeResult

MAX_ERROR_STREAK = 3  # セッションのエラーが続いたときに試し直す回数


SESSION_ERROR_NOTE = "エージェントのセッションのエラーが続いた（セッションのログを確かめる）"


def error_streak(node_context: NodeContext) -> NodeResult:
    """セッションのエラーを数える。続けば、この試行を不合格にする。"""
    streak = int(node_context.context.get("error_streak", 0)) + 1
    if streak > MAX_ERROR_STREAK:
        return NodeResult(
            "give_up", updates={"failure_reason": SESSION_ERROR_NOTE}, note=SESSION_ERROR_NOTE
        )
    return NodeResult(
        "retry", updates={"error_streak": streak}, note=f"エラー（{streak} 回目）。試し直す"
    )
