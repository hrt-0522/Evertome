"""Claude Agent SDK でエージェントを 1 回動かし、結果を型付きで返す。

待ちとやり直しはここではしない（実行器が決める）。届いたメッセージはすべて
生ログ（JSON Lines）に残す。途中で落ちても、そこまでのログは残る。
"""

import dataclasses
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    RateLimitEvent,
    ResultMessage,
    SystemMessage,
    query,
)

from textbook_creator.common.files import now_iso

SessionStatus = Literal["ok", "unavailable", "error"]
UNAVAILABLE_API_STATUSES = {429, 529}


@dataclass
class ModelTurn:
    """モデルの 1 回の応答。同じ message_id のメッセージは 1 つにまとめる。"""

    message_id: str
    model: str
    first_seen: str
    last_seen: str
    usage: dict[str, Any] = field(default_factory=dict)


@dataclass
class SessionOutcome:
    status: SessionStatus
    log_path: Path
    started_at: str
    ended_at: str
    result_text: str | None = None
    structured_output: Any = None
    session_id: str | None = None
    num_turns: int = 0
    cost_usd: float | None = None
    usage: dict[str, Any] = field(default_factory=dict)
    models: list[str] = field(default_factory=list)
    duration_ms: int | None = None
    api_error_status: int | None = None
    subtype: str | None = None
    limit_resets_at: int | None = None
    limit_type: str | None = None
    error_message: str | None = None
    # 開始時の init メッセージ（読み込まれた道具・スキル・モデル・権限のモード）
    init: dict[str, Any] | None = None
    turns: list[ModelTurn] = field(default_factory=list)


SessionRunner = Callable[[str, ClaudeAgentOptions, Path], Awaitable[SessionOutcome]]


def message_to_record(message: Any) -> dict[str, Any]:
    record: dict[str, Any] = {"type": type(message).__name__, "received_at": now_iso()}
    if dataclasses.is_dataclass(message) and not isinstance(message, type):
        try:
            record.update(dataclasses.asdict(message))
        except Exception:  # 入れ子に複製できない値があるとき
            record["repr"] = repr(message)
    else:
        record["repr"] = repr(message)
    return record


def decide_status(result: ResultMessage | None, limit_rejected: bool) -> SessionStatus:
    """作業できたか（ok）、利用枠の上限などで動けなかったか（unavailable）。"""
    if limit_rejected:
        return "unavailable"
    if result is None:
        return "error"
    if result.api_error_status in UNAVAILABLE_API_STATUSES or result.num_turns == 0:
        return "unavailable"
    return "error" if result.is_error else "ok"


async def run_session(prompt: str, options: ClaudeAgentOptions, log_path: Path) -> SessionOutcome:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    started_at = now_iso()
    result: ResultMessage | None = None
    init: dict[str, Any] | None = None
    turns: dict[str, ModelTurn] = {}
    limit_resets_at: int | None = None
    limit_type: str | None = None
    limit_rejected = False
    error_message: str | None = None

    with log_path.open("w", encoding="utf-8") as log_file:

        def write_log(record: dict[str, Any]) -> None:
            log_file.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
            log_file.flush()

        try:
            # ResultMessage のあとにもイベントが届くことがあるので、最後まで読む
            async for message in query(prompt=prompt, options=options):
                write_log(message_to_record(message))
                if isinstance(message, ResultMessage):
                    result = message
                elif isinstance(message, SystemMessage) and message.subtype == "init":
                    init = dict(message.data)
                elif isinstance(message, AssistantMessage):
                    record_turn(turns, message)
                elif isinstance(message, RateLimitEvent):
                    info = message.rate_limit_info
                    if info.status == "rejected":
                        limit_rejected = True
                        limit_resets_at = info.resets_at
                        limit_type = info.rate_limit_type
        except Exception as error:  # query() はエラーの結果を返したあと、例外を投げる
            error_message = f"{type(error).__name__}: {error}"
            write_log({"type": "exception", "message": error_message, "at": now_iso()})

    outcome = SessionOutcome(
        status=decide_status(result, limit_rejected),
        log_path=log_path,
        started_at=started_at,
        ended_at=now_iso(),
        limit_resets_at=limit_resets_at,
        limit_type=limit_type,
        error_message=error_message,
        init=init,
        turns=list(turns.values()),
    )
    if result is not None:
        outcome.result_text = result.result
        outcome.structured_output = result.structured_output
        outcome.session_id = result.session_id
        outcome.num_turns = result.num_turns
        outcome.cost_usd = result.total_cost_usd
        outcome.usage = result.usage or {}
        outcome.models = list((result.model_usage or {}).keys())
        outcome.duration_ms = result.duration_ms
        outcome.api_error_status = result.api_error_status
        outcome.subtype = result.subtype
        if result.is_error and not error_message:
            outcome.error_message = (result.errors or [result.result or ""])[0]
    return outcome


def record_turn(turns: dict[str, ModelTurn], message: AssistantMessage) -> None:
    """同じ応答が複数のメッセージに分かれて届くので、message_id でまとめる。

    usage は同じ応答の中で重なって届くことがあるので、足さずに最後の値を使う。
    """
    message_id = message.message_id or f"anonymous-{len(turns)}"
    seen_at = now_iso()
    turn = turns.get(message_id)
    if turn is None:
        turn = ModelTurn(message_id, message.model, first_seen=seen_at, last_seen=seen_at)
        turns[message_id] = turn
    turn.last_seen = seen_at
    if message.usage:
        turn.usage = dict(message.usage)
