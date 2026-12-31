from datetime import UTC, datetime, timedelta

from evertome.workflow.runtime import RateLimited, WaitPolicy, decide_wait
from evertome.workflow.runtime.limits import NETWORK

NOW = datetime(2026, 11, 7, 1, 0, tzinfo=UTC)


def seconds_until(decision) -> float:
    return (decision.until - NOW).total_seconds()


def test_known_reset_waits_with_margin():
    decision = decide_wait(WaitPolicy(), RateLimited("x", int(NOW.timestamp()) + 600), 1, NOW)
    assert decision.action == "wait"
    assert seconds_until(decision) == 660
    assert not decision.notify


def test_weekly_reset_days_away_still_waits_and_notifies():
    days_away = int(NOW.timestamp()) + 3 * 24 * 3600
    decision = decide_wait(WaitPolicy(), RateLimited("x", days_away, "seven_day"), 1, NOW)
    assert decision.action == "wait"
    assert seconds_until(decision) == 3 * 24 * 3600 + 60
    assert decision.notify


def test_unknown_reset_backs_off_up_to_a_ceiling():
    waits = [
        seconds_until(decide_wait(WaitPolicy(), RateLimited("x"), n, NOW)) for n in (1, 2, 3, 4, 5)
    ]
    assert waits == [1800, 3600, 7200, 14400, 14400]


def test_many_consecutive_failures_never_pause_by_default():
    policy = WaitPolicy(notify_wait_seconds=10**9)  # 待ちの長さでは通知しない
    known = int(NOW.timestamp()) + 600
    decisions = [decide_wait(policy, RateLimited("x", known), n, NOW) for n in range(1, 40)]
    assert all(decision.action == "wait" for decision in decisions)
    notified = [n for n, decision in enumerate(decisions, start=1) if decision.notify]
    assert notified == [6, 12, 18, 24, 30, 36]


def test_pause_only_when_limits_are_configured():
    policy = WaitPolicy(max_wait_seconds=6 * 3600, max_consecutive=12)
    days_away = int(NOW.timestamp()) + 3 * 24 * 3600
    assert decide_wait(policy, RateLimited("x", days_away), 1, NOW).action == "pause"
    assert decide_wait(policy, RateLimited("x", int(NOW.timestamp())), 13, NOW).action == "pause"


def test_waiting_for_a_person_retries_at_a_fixed_interval_and_notifies_at_once():
    limited = RateLimited("ログインを入れ直して", retry_after_seconds=600, needs_person=True)
    first = decide_wait(WaitPolicy(), limited, 1, NOW)
    assert first.action == "wait" and seconds_until(first) == 600
    assert first.notify and first.reason == "ログインを入れ直して"
    assert not decide_wait(WaitPolicy(), limited, 2, NOW).notify
    assert seconds_until(decide_wait(WaitPolicy(), limited, 5, NOW)) == 600  # 延ばさない


def test_unknown_wait_names_why_it_cannot_run():
    """利用枠でない理由（立ち上がらない など）で待つときは、通知の理由をその言葉にする（#327）。"""
    now = datetime(2026, 12, 10, 17, 12, tzinfo=UTC)
    decision = decide_wait(WaitPolicy(), RateLimited("x", limit_type="startup"), 1, now)
    assert decision.action == "wait" and decision.until == now + timedelta(seconds=1800)
    assert "startup" in decision.reason and "利用枠" not in decision.reason


def test_wait_reasons_carry_a_code_and_values():
    """待ちの理由は文と一緒に code と値も持つ。画面が言語ごとに言い直す（#466）。"""
    known = int(NOW.timestamp()) + 600
    reset = decide_wait(WaitPolicy(), RateLimited("x", known, "five_hour"), 1, NOW)
    assert (reset.code, reset.values) == ("quota_reset", {"limit_type": "five_hour"})
    assert decide_wait(WaitPolicy(), RateLimited("x"), 1, NOW).code == "quota_unknown"
    blocked = decide_wait(WaitPolicy(), RateLimited("x", limit_type="startup"), 1, NOW)
    assert (blocked.code, blocked.values) == ("blocked", {"limit_type": "startup"})
    policy = WaitPolicy(max_consecutive=3, max_wait_seconds=3600)
    many = decide_wait(policy, RateLimited("x", known), 4, NOW)
    assert (many.code, many.values) == ("too_many_waits", {"count": "3"})
    far = decide_wait(policy, RateLimited("x", known + 7200), 1, NOW)
    assert (far.code, far.values) == ("too_far", {"hours": "1"})


def test_a_lost_network_is_checked_every_minute_for_as_long_as_it_takes():
    limited = RateLimited("つながらない", limit_type=NETWORK)
    first = decide_wait(WaitPolicy(), limited, 1, NOW)
    assert first.action == "wait" and seconds_until(first) == 60 and first.code == "network"
    assert "ネット" in first.reason and "利用枠" not in first.reason and not first.notify
    assert decide_wait(WaitPolicy(), limited, 6, NOW).notify
    later = decide_wait(WaitPolicy(), limited, 600, NOW)
    assert later.action == "wait" and seconds_until(later) == 60 and not later.notify
