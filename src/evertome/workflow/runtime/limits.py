"""エージェントが動けないとき（利用枠の上限・人の対応待ち）の待ち方。

止めない：上限が戻る時刻が分かれば、何日先でもそこまで待つ。分からなければ、
間隔を延ばしながら待ってやり直す。待ちが長いとき、続けて動けないときは、止めずに通知だけ出す。
一時停止（pause）は、上限を明示して設定したときにだけ起きる。

人の対応が要るとき（needs_person。例：ログインの入れ直し）は、決まった間隔（retry_after_seconds）で
確かめ直し、1 回目から通知する。人が直せば、次に確かめたときに自動で続きから動く。

ネットにつながらないとき（limit_type が NETWORK）は、回数で打ち切らず、短い間隔で確かめ直す。
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal

NETWORK = "network"  # AI のサーバーにつながらない


class RateLimited(Exception):
    """エージェントが動けなかった（利用枠の上限、人の対応待ち）。試行には数えない。"""

    def __init__(
        self,
        message: str,
        resets_at: int | None = None,
        limit_type: str | None = None,
        *,
        retry_after_seconds: int | None = None,
        needs_person: bool = False,
    ) -> None:
        super().__init__(message)
        self.resets_at = resets_at  # 上限が戻る Unix 時刻（分からなければ None）
        self.limit_type = limit_type  # five_hour、seven_day、login など
        self.retry_after_seconds = retry_after_seconds  # 決まった間隔で確かめ直すとき
        self.needs_person = needs_person  # 人が直すまで動けない（1 回目から通知する）


@dataclass(frozen=True)
class WaitPolicy:
    margin_seconds: int = 60  # 戻る時刻に足す余裕
    unknown_wait_seconds: int = 1800  # 戻る時刻が分からないときの最初の待ち
    unknown_wait_max_seconds: int = 4 * 3600  # 分からないときの待ちの上限（倍々に延ばす）
    network_wait_seconds: int = 60  # ネットにつながらないとき、確かめ直すまでの間隔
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
    reason: str  # 日本語の文
    notify: bool = False
    # 画面が言語ごとに言い直すための code と値（#466）
    code: str = "other"
    values: dict[str, str] = field(default_factory=dict)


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
        code, values = "quota_reset", {"limit_type": limited.limit_type or ""}
    elif limited.limit_type == NETWORK:
        until = now + timedelta(seconds=policy.network_wait_seconds)
        reason = "ネットにつながらない。つながるまで待つ"
        code, values = "network", {}
    elif limited.retry_after_seconds is not None:
        until = now + timedelta(seconds=limited.retry_after_seconds)
        reason = str(limited)
        code, values = "retry_after", {"seconds": str(limited.retry_after_seconds)}
    else:
        seconds = min(
            policy.unknown_wait_seconds * 2 ** max(consecutive - 1, 0),
            policy.unknown_wait_max_seconds,
        )
        until = now + timedelta(seconds=seconds)
        reason = (
            f"動けない（{limited.limit_type}）。間隔を延ばしながら待つ"
            if limited.limit_type
            else "利用枠の上限（戻る時刻が不明）。間隔を延ばしながら待つ"
        )
        code, values = (
            ("blocked", {"limit_type": limited.limit_type})
            if limited.limit_type
            else ("quota_unknown", {})
        )

    if policy.max_consecutive is not None and consecutive > policy.max_consecutive:
        count = policy.max_consecutive
        return WaitDecision(
            "pause",
            until,
            f"{count} 回続けて動けなかった",
            True,
            "too_many_waits",
            {"count": str(count)},
        )
    wait_seconds = (until - now).total_seconds()
    if policy.max_wait_seconds is not None and wait_seconds > policy.max_wait_seconds:
        hours = policy.max_wait_seconds // 3600
        return WaitDecision(
            "pause", until, f"戻るのが {hours} 時間より先", True, "too_far", {"hours": str(hours)}
        )
    notify = (
        wait_seconds > policy.notify_wait_seconds
        or (consecutive > 0 and consecutive % policy.notify_consecutive == 0)
        or (limited.needs_person and consecutive == 1)
    )
    if limited.limit_type == NETWORK:  # 何日も続くことがあるので、知らせるのは 1 度だけ
        notify = consecutive == policy.notify_consecutive
    return WaitDecision("wait", until, reason, notify, code, values)
