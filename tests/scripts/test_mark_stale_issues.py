"""動きのない Issue に印を付けるかの判断（scripts/mark_stale_issues.py。#160）。"""

import importlib.util
from datetime import UTC, datetime, timedelta
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "mark_stale_issues", REPOSITORY / "scripts" / "mark_stale_issues.py"
)
assert spec and spec.loader
stale = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stale)

NOW = datetime(2026, 12, 31, tzinfo=UTC)


def issue(updated_days_ago: float, labels=(), **extra):
    updated = NOW - timedelta(days=updated_days_ago)
    return {
        "updated_at": updated.isoformat().replace("+00:00", "Z"),
        "labels": [{"name": name} for name in labels],
        **extra,
    }


def test_an_issue_idle_for_the_threshold_is_marked():
    assert stale.decide(issue(14), None, NOW) == "mark"


def test_a_recently_updated_issue_is_left_alone():
    assert stale.decide(issue(13.9), None, NOW) is None


def test_pull_requests_are_ignored():
    assert stale.decide(issue(30, pull_request={}), None, NOW) is None


def test_our_own_label_and_comment_do_not_count_as_activity():
    marked = NOW - timedelta(days=1)
    labeled = issue(1, labels=[stale.LABEL])  # 印を付けたときの更新だけ
    assert stale.decide(labeled, marked, NOW) is None


def test_activity_after_marking_removes_the_mark():
    marked = NOW - timedelta(days=3)
    touched = issue(1, labels=[stale.LABEL])
    assert stale.decide(touched, marked, NOW) == "unmark"


def test_the_comment_carries_the_marker_and_never_closes():
    body = stale.comment_body()
    assert stale.MARKER in body and "自動では閉じません" in body
