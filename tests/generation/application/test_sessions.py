"""画面のログインのセッション（application/sessions.py。#151・#283）。"""

import pytest

from evertome.generation.application.sessions import PendingLogins, Sessions, safe_return_path
from evertome.generation.domain.auth import LoginFailedError, Principal

ALICE = Principal("auth0|alice", "screen", ("read", "operate", "admin"), "token")
RENEWED = Principal("auth0|alice", "screen", ("read",), "token")


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_a_session_lasts_until_its_access_token_expires_and_is_renewed_then():
    clock = Clock()
    used: list[str] = []

    def renew(refresh_token):
        used.append(refresh_token)
        return RENEWED, 60, "rt-2"

    sessions = Sessions(renew=renew, clock=clock)
    session_id = sessions.create(ALICE, 3600, "rt-1")
    clock.now += 3599
    assert sessions.get(session_id) == ALICE and used == []
    clock.now += 1
    assert sessions.get(session_id) == RENEWED  # 取り直した範囲に替わる（提供元で範囲を減らせる）
    clock.now += 60
    assert sessions.get(session_id) == RENEWED
    assert used == ["rt-1", "rt-2"]  # 入れ替わったリフレッシュトークンを使う


def test_a_session_that_cannot_be_renewed_ends():
    clock = Clock()

    def revoked(refresh_token):
        raise LoginFailedError("invalid_grant")

    sessions = Sessions(renew=revoked, clock=clock)
    session_id = sessions.create(ALICE, 10, "rt")
    clock.now += 10
    assert sessions.get(session_id) is None
    assert session_id not in sessions.entries


def test_a_session_without_a_refresh_token_simply_expires():
    clock = Clock()
    sessions = Sessions(renew=lambda token: (ALICE, 10, ""), clock=clock)
    session_id = sessions.create(ALICE, 10)
    clock.now += 10
    assert sessions.get(session_id) is None


def test_the_mac_screen_session_lasts_thirty_days_and_ends_on_logout():
    clock = Clock()
    sessions = Sessions(clock=clock)
    session_id = sessions.create(ALICE)
    clock.now += 30 * 24 * 3600 - 1
    assert sessions.get(session_id) == ALICE
    sessions.end(session_id)
    assert sessions.get(session_id) is None


def test_a_pending_login_can_be_finished_once_and_only_in_time():
    clock = Clock()
    pending_logins = PendingLogins(clock=clock)
    state, pending = pending_logins.start("http://x/cb", "/#/books/a")
    assert len(pending.code_verifier) >= 43 and len(state) >= 32
    assert pending_logins.finish(state) == pending
    assert pending_logins.finish(state) is None  # 2 回目は使えない
    late, _ = pending_logins.start("http://x/cb", "/")
    clock.now += 600
    assert pending_logins.finish(late) is None
    assert pending_logins.finish("unknown") is None


def test_old_pending_logins_are_swept():
    clock = Clock()
    pending_logins = PendingLogins(clock=clock)
    for _ in range(3):
        pending_logins.start("http://x/cb", "/")
    clock.now += 601
    pending_logins.start("http://x/cb", "/")
    assert len(pending_logins.entries) == 1


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("/", "/"),
        ("/#/books/abc", "/#/books/abc"),
        (None, "/"),
        ("", "/"),
        ("https://evil.test/", "/"),
        ("//evil.test/", "/"),
        ("/\\evil.test", "/"),
        ("/\r\nSet-Cookie: x", "/"),
        ("books", "/"),
    ],
)
def test_only_paths_inside_this_screen_are_allowed_after_login(value, expected):
    assert safe_return_path(value) == expected
