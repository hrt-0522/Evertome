"""Claude Agent SDK でエージェントを 1 回動かし、結果を型付きで返す。

待ちとやり直しはここではしない（実行器が決める）。届いたメッセージはすべて
生ログ（JSON Lines）に残す。途中で落ちても、そこまでのログは残る。

エージェントは必ずアプリ専用のログイン（login.py）で起こす。
ターミナルの claude のログインは使わない。
ログインで動けなかったときは unauthenticated にし、そのことをログインの状態に残す（画面に出す）。
"""

import dataclasses
import json
import re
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

from evertome.common.files import now_iso
from evertome.generation.adapters.claude.login import LOGIN_NOTICE, AppLogin
from evertome.workflow.runtime.limits import NETWORK

# unauthenticated：ログインが使えない（未設定・期限切れ）。人がトークンを入れ直すまで動けない
SessionStatus = Literal["ok", "unavailable", "unauthenticated", "error"]
# claude がログインで動けなかったときの結果の書き出し
# （AssistantMessage の error が届かないときの控え）
LOGIN_FAILURE_PREFIXES = ("Failed to authenticate", "Not logged in", "Invalid API key")
UNAVAILABLE_API_STATUSES = {429, 529}
# CLI が立ち上がらなかった（SDK の初期化の待ちが切れた）ときの例外の文言。メッセージを 1 つも
# 受け取らないままこれで終わったら、章の誤りではなく動かす側の不調なので、待ってやり直す（#327）
STARTUP_TIMEOUT_MESSAGE = "Control request timeout: initialize"
STARTUP_LIMIT_TYPE = "startup"
# サーバーに届かなかったときの結果の文（状態の番号は付かず、subtype は success のまま。#771）。
# 応答が長すぎるなど、同じ書き出しで何度やっても直らないエラーとは分ける
UNREACHABLE = re.compile(
    r"^API Error: .*(reach the API|connect|timed out|network|socket"
    r"|ENOTFOUND|EAI_AGAIN|ECONN|ETIMEDOUT|ENETUNREACH|EHOSTUNREACH)",
    re.IGNORECASE,
)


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


def login_failed(result: ResultMessage | None) -> bool:
    if result is None or not result.is_error or not isinstance(result.result, str):
        return False
    return result.result.startswith(LOGIN_FAILURE_PREFIXES)


def unreachable(result: ResultMessage | None) -> bool:
    return bool(
        result is not None
        and result.is_error
        and result.api_error_status is None
        and UNREACHABLE.search(result.result or "")
    )


def decide_status(
    result: ResultMessage | None, limit_rejected: bool, authentication_failed: bool = False
) -> SessionStatus:
    """作業できたか（ok）、利用枠の上限などで動けなかったか（unavailable）、
    ログインが使えなかったか（unauthenticated）。"""
    if authentication_failed or login_failed(result):
        return "unauthenticated"
    if limit_rejected:
        return "unavailable"
    if result is None:
        return "error"
    if result.api_error_status in UNAVAILABLE_API_STATUSES or result.num_turns == 0:
        return "unavailable"
    return "error" if result.is_error else "ok"


async def run_session(
    prompt: str,
    options: ClaudeAgentOptions,
    log_path: Path,
    *,
    login: AppLogin | None = None,
) -> SessionOutcome:
    login = login or AppLogin()
    # 役が決めた環境変数（検証役の VERIFY_ENV など）は残し、ログインの分だけ足す
    options = dataclasses.replace(options, env={**options.env, **login.agent_environment()})
    log_path.parent.mkdir(parents=True, exist_ok=True)
    started_at = now_iso()
    result: ResultMessage | None = None
    init: dict[str, Any] | None = None
    turns: dict[str, ModelTurn] = {}
    limit_resets_at: int | None = None
    limit_type: str | None = None
    limit_rejected = False
    authentication_failed = False
    received_any = False
    error_message: str | None = None

    with log_path.open("w", encoding="utf-8") as log_file:

        def write_log(record: dict[str, Any]) -> None:
            log_file.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
            log_file.flush()

        try:
            # ResultMessage のあとにもイベントが届くことがあるので、最後まで読む
            async for message in query(prompt=prompt, options=options):
                write_log(message_to_record(message))
                received_any = True
                if isinstance(message, ResultMessage):
                    result = message
                elif isinstance(message, SystemMessage) and message.subtype == "init":
                    init = dict(message.data)
                elif isinstance(message, AssistantMessage):
                    record_turn(turns, message)
                    if message.error == "authentication_failed":
                        authentication_failed = True
                elif isinstance(message, RateLimitEvent):
                    info = message.rate_limit_info
                    if info.status == "rejected":
                        limit_rejected = True
                        limit_resets_at = info.resets_at
                        limit_type = info.rate_limit_type
        except Exception as error:  # query() はエラーの結果を返したあと、例外を投げる
            error_message = f"{type(error).__name__}: {error}"
            write_log({"type": "exception", "message": error_message, "at": now_iso()})
            if not received_any and STARTUP_TIMEOUT_MESSAGE in str(error):
                limit_rejected = True
                limit_type = STARTUP_LIMIT_TYPE

    if limit_type is None and unreachable(result):
        limit_type = NETWORK
    outcome = SessionOutcome(
        status=decide_status(result, limit_rejected, authentication_failed),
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
        outcome.models = list((result.model_usage or {}).keys()) or list(
            dict.fromkeys(turn.model for turn in outcome.turns if turn.model)
        )
        outcome.duration_ms = result.duration_ms
        outcome.api_error_status = result.api_error_status
        outcome.subtype = result.subtype
        if result.is_error and not error_message:
            outcome.error_message = (result.errors or [result.result or ""])[0]
    if outcome.status == "unauthenticated":
        detail = outcome.error_message or outcome.result_text or ""
        outcome.error_message = f"{LOGIN_NOTICE}（{detail}）" if detail else LOGIN_NOTICE
        login.record_failure(outcome.error_message)
    elif outcome.status == "ok":
        login.record_success()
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
