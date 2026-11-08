"""利用枠の上限に当たったときの待ち方。

止めない：上限が戻る時刻が分かれば、何日先でもそこまで待つ。分からなければ、
間隔を延ばしながら待ってやり直す。待ちが長いとき、続けて動けないときは、止めずに通知だけ出す。
一時停止（pause）は、上限を明示して設定したときにだけ起きる。
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal


class RateLimited(Exception):
    """エージェントが利用枠の上限で動けなかった。試行には数えない。"""

    def __init__(
        self,
        message: str,
        resets_at: int | None = None,
        limit_type: str | None = None,
    ) -> None:
        super().__init__(message)
        self.resets_at = resets_at  # 上限が戻る Unix 時刻（分からなければ None）
        self.limit_type = limit_type  # five_hour、seven_day など


@dataclass(frozen=True)
class WaitPolicy:
    margin_seconds: int = 60  # 戻る時刻に足す余裕
    unknown_wait_seconds: int = 1800  # 戻る時刻が分からないときの最初の待ち
    unknown_wait_max_seconds: int = 4 * 3600  # 分からないときの待ちの上限（倍々に延ばす）
    poll_seconds: int = 60  # 待っているあいだに時刻と停止の指示を確かめる間隔
    notify_wait_seconds: int = 3600  # これより長く待つときは通知する
    notify_consecutive: int = 6  # 同じノードで続けて動けなかったら通知する（以後この回数ごと）
    # 次の 2 つは None なら止めない（既定）。数を入れたときだけ一時停止する
    max_wait_seconds: int | None = None
    max_consecutive: int | None = None


@dataclass(frozen=True)
class WaitDecision:
    action: Literal["wait", "pause"]
    until: datetime
    reason: str
    notify: bool = False


def decide_wait(
    policy: WaitPolicy,
    limited: RateLimited,
    consecutive: int,
    now: datetime | None = None,
) -> WaitDecision:
    now = now or datetime.now(UTC)
    if limited.resets_at is not None:
        until = datetime.fromtimestamp(limited.resets_at, UTC) + timedelta(
            seconds=policy.margin_seconds
        )
        until = max(until, now + timedelta(seconds=policy.margin_seconds))
        reason = f"利用枠の上限（{limited.limit_type or '種類不明'}）。戻る時刻まで待つ"
    else:
        seconds = min(
            policy.unknown_wait_seconds * 2 ** max(consecutive - 1, 0),
            policy.unknown_wait_max_seconds,
        )
        until = now + timedelta(seconds=seconds)
        reason = "利用枠の上限（戻る時刻が不明）。間隔を延ばしながら待つ"

    if policy.max_consecutive is not None and consecutive > policy.max_consecutive:
        return WaitDecision("pause", until, f"{policy.max_consecutive} 回続けて動けなかった", True)
    wait_seconds = (until - now).total_seconds()
    if policy.max_wait_seconds is not None and wait_seconds > policy.max_wait_seconds:
        hours = policy.max_wait_seconds // 3600
        return WaitDecision("pause", until, f"戻るのが {hours} 時間より先", True)
    notify = wait_seconds > policy.notify_wait_seconds or (
        consecutive > 0 and consecutive % policy.notify_consecutive == 0
    )
    return WaitDecision("wait", until, reason, notify)
