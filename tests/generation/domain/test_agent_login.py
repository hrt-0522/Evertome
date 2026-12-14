from datetime import UTC, datetime, timedelta

import pytest

from evertome.generation.domain.agent_login import LoginStatus, LoginTokenError, check_token

NOW = datetime(2026, 12, 6, tzinfo=UTC)


def test_token_is_trimmed():
    assert check_token("  sk-ant-oat01-abc\n") == "sk-ant-oat01-abc"


@pytest.mark.parametrize(
    ("token", "words"),
    [("", "空"), ("sk-ant-oat01 abc", "空白"), ("sk-ant-api03-abc", "API キー")],
)
def test_unusable_tokens_are_refused(token, words):
    with pytest.raises(LoginTokenError, match=words):
        check_token(token)


def test_state_follows_the_saved_token_and_failures():
    assert LoginStatus(configured=False).state(NOW) == "missing"
    fresh = LoginStatus(configured=True, saved_at=NOW - timedelta(days=10))
    assert fresh.state(NOW) == "ok"
    assert fresh.expires_hint == NOW + timedelta(days=355)
    old = LoginStatus(configured=True, saved_at=NOW - timedelta(days=340))
    assert old.state(NOW) == "renew_soon"
    failed = LoginStatus(configured=True, saved_at=NOW, failed_at=NOW, failure_message="切れた")
    assert failed.state(NOW) == "failed"
    assert failed.to_json(NOW)["failure_message"] == "切れた"
