"""外から開いた画面のログイン（BFF。routers/session.py の :login・:callback・:logout。#283）。

提供元は偽物：認可の場所を返し、コードをテストの署名の鍵で作ったアクセストークンに替える。"""

import urllib.parse

import pytest
from fastapi.testclient import TestClient

from textbook_creator.domain.auth import LoginFailedError, TokenSet
from textbook_creator.entrypoints.api.app import create_app
from textbook_creator.entrypoints.api.routers.session import LOGIN_STATE_COOKIE
from textbook_creator.entrypoints.api.security import SESSION_COOKIE, RequestGuard
from textbook_creator.entrypoints.bootstrap import (
    make_login,
    make_publisher,
    make_supervisor,
    open_book,
)

from .conftest import fake_access, make_token

ORIGIN = "http://testserver"
CALLBACK = f"{ORIGIN}/api/v1/session:callback"


class FakeProvider:
    """BrowserLogin の偽物。出したコードと、やり取りを覚える。"""

    def __init__(self):
        self.codes: dict[str, tuple[str, str]] = {}  # コード → (戻り先, PKCE の元の値)
        self.refreshed: list[str] = []
        self.revoked = False
        self.scopes = ("read", "operate", "admin")

    def authorization_url(self, redirect_uri, state, code_verifier):
        code = f"code-{len(self.codes)}"
        self.codes[code] = (redirect_uri, code_verifier)
        query = urllib.parse.urlencode({"state": state, "redirect_uri": redirect_uri, "code": code})
        return f"https://idp.test/authorize?{query}"

    def exchange(self, code, redirect_uri, code_verifier):
        if self.codes.pop(code, None) != (redirect_uri, code_verifier):
            raise LoginFailedError("invalid_grant")
        return TokenSet(make_token(self.scopes, azp="screen"), 3600, "rt-1")

    def refresh(self, refresh_token):
        self.refreshed.append(refresh_token)
        if self.revoked:
            raise LoginFailedError("invalid_grant")
        return TokenSet(make_token(("read",), azp="screen"), 3600, "rt-2")

    def logout_url(self, return_to):
        return "https://idp.test/oidc/logout?" + urllib.parse.urlencode(
            {"post_logout_redirect_uri": return_to}
        )


@pytest.fixture
def provider() -> FakeProvider:
    return FakeProvider()


def make_client(library, backup, browser_login) -> TestClient:
    app = create_app(
        library,
        make_supervisor(library),
        RequestGuard(8765, extra_hosts=("testserver",)),
        poll_seconds=0.05,
        supervise=False,
        open_book=open_book,
        publisher=make_publisher(library.books_dir),
        agent_login=make_login(),
        backup_repositories=backup,
        browser_login=browser_login,
        **fake_access(library.books_dir),
    )
    # 外から開いたブラウザ：トークンを持たず、クッキーだけ（リダイレクトは自分で追う）
    return TestClient(app, base_url=ORIGIN, follow_redirects=False)


@pytest.fixture
def browser(library, backup, provider) -> TestClient:
    return make_client(library, backup, provider)


def query_of(url: str) -> dict[str, str]:
    return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))


def come_back(browser: TestClient, to_provider: dict[str, str]):
    """提供元から、渡されたコードと state を持って戻る。"""
    params = {"code": to_provider["code"], "state": to_provider["state"]}
    return browser.get("/api/v1/session:callback", params=params)


def log_in(browser: TestClient, return_to: str = "/") -> dict[str, str]:
    """提供元に飛び、戻ってくるまで。戻りの答えの場所とクッキーを返す。"""
    started = browser.get("/api/v1/session:login", params={"return_to": return_to})
    assert started.status_code == 303
    to_provider = query_of(started.headers["location"])
    back = browser.get(
        "/api/v1/session:callback",
        params={"code": to_provider["code"], "state": to_provider["state"]},
    )
    assert back.status_code == 303
    return {"location": back.headers["location"], "set-cookie": back.headers.get("set-cookie", "")}


def test_without_a_session_the_api_refuses_and_points_to_the_provider(browser):
    response = browser.get("/api/v1/books")
    assert response.status_code == 401
    assert "resource_metadata" in response.headers["WWW-Authenticate"]


def test_logging_in_through_the_provider_gives_a_strict_httponly_cookie(browser, provider):
    started = browser.get("/api/v1/session:login", params={"return_to": "/#/books/abc"})
    assert started.status_code == 303
    location = started.headers["location"]
    assert location.startswith("https://idp.test/authorize")
    to_provider = query_of(location)
    assert to_provider["redirect_uri"] == CALLBACK
    state_cookie = started.headers["set-cookie"]
    assert f"{LOGIN_STATE_COOKIE}={to_provider['state']}" in state_cookie
    assert "HttpOnly" in state_cookie and "SameSite=lax" in state_cookie

    back = browser.get(
        "/api/v1/session:callback",
        params={"code": to_provider["code"], "state": to_provider["state"]},
    )
    assert back.status_code == 303
    assert back.headers["location"] == f"{ORIGIN}/#/books/abc"
    cookies = back.headers.get_list("set-cookie")
    session_cookie = next(cookie for cookie in cookies if cookie.startswith(f"{SESSION_COOKIE}="))
    assert "HttpOnly" in session_cookie and "SameSite=strict" in session_cookie
    assert "rt-1" not in "".join(cookies) and "eyJ" not in "".join(
        cookies
    )  # トークンはブラウザに渡さない
    assert any(
        cookie.startswith(f'{LOGIN_STATE_COOKIE}=""') for cookie in cookies
    )  # 途中の状態は消す

    me = browser.get("/api/v1/session")
    assert me.status_code == 200
    assert me.json()["subject"] == "auth0|tester" and me.json()["kind"] == "token"
    assert browser.get("/api/v1/books").status_code == 200


def test_a_callback_whose_state_does_not_match_is_refused(browser):
    started = browser.get("/api/v1/session:login")
    to_provider = query_of(started.headers["location"])
    # よそで始めたログインのコードを、このブラウザで使わせる（ログインの CSRF）
    browser.cookies.clear()
    back = browser.get(
        "/api/v1/session:callback",
        params={"code": to_provider["code"], "state": to_provider["state"]},
    )
    assert back.status_code == 303
    assert "login_error" in query_of(back.headers["location"])
    assert SESSION_COOKIE not in back.headers.get("set-cookie", "")
    assert browser.get("/api/v1/session").status_code == 401


def test_a_state_can_be_used_only_once(browser):
    started = browser.get("/api/v1/session:login")
    to_provider = query_of(started.headers["location"])
    params = {"code": to_provider["code"], "state": to_provider["state"]}
    browser.get("/api/v1/session:callback", params=params)
    browser.cookies.set(LOGIN_STATE_COOKIE, to_provider["state"], path="/api/v1")
    again = browser.get("/api/v1/session:callback", params=params)
    assert "login_error" in query_of(again.headers["location"])


def test_a_denied_login_returns_to_the_screen_with_the_reason(browser):
    started = browser.get("/api/v1/session:login")
    state = query_of(started.headers["location"])["state"]
    back = browser.get(
        "/api/v1/session:callback",
        params={
            "state": state,
            "error": "access_denied",
            "error_description": "このアカウントでは Textbook Creator を使えません",
        },
    )
    assert query_of(back.headers["location"]) == {
        "login_error": "このアカウントでは Textbook Creator を使えません"
    }
    assert browser.get("/api/v1/session").status_code == 401


def test_a_code_that_the_provider_refuses_does_not_log_in(browser, provider):
    started = browser.get("/api/v1/session:login")
    to_provider = query_of(started.headers["location"])
    provider.codes.clear()
    back = browser.get(
        "/api/v1/session:callback",
        params={"code": to_provider["code"], "state": to_provider["state"]},
    )
    assert "login_error" in query_of(back.headers["location"])
    assert browser.get("/api/v1/session").status_code == 401


def test_a_token_for_another_api_does_not_log_in(browser, provider, monkeypatch):
    monkeypatch.setattr(
        provider,
        "exchange",
        lambda *args: TokenSet(make_token(aud="https://other.test/"), 3600, ""),
    )
    to_provider = query_of(browser.get("/api/v1/session:login").headers["location"])
    back = browser.get(
        "/api/v1/session:callback",
        params={"code": to_provider["code"], "state": to_provider["state"]},
    )
    assert "login_error" in query_of(back.headers["location"])


@pytest.mark.parametrize("return_to", ["https://evil.test/", "//evil.test/", "/\\evil.test"])
def test_login_never_sends_the_browser_elsewhere(browser, return_to):
    assert log_in(browser, return_to)["location"] == f"{ORIGIN}/"


def test_the_session_is_renewed_and_ends_when_the_provider_revokes_it(
    browser, provider, monkeypatch
):
    log_in(browser)
    api = browser.app.state.api
    for session in api.sessions.entries.values():
        session.expires = 0  # アクセストークンの期限が来た
    me = browser.get("/api/v1/session")
    assert me.status_code == 200 and me.json()["scopes"] == ["read"]  # 取り直したトークンの範囲
    assert provider.refreshed == ["rt-1"]
    provider.revoked = True
    for session in api.sessions.entries.values():
        session.expires = 0
    assert browser.get("/api/v1/session").status_code == 401
    assert provider.refreshed == ["rt-1", "rt-2"]


def test_logging_out_ends_the_session_and_the_provider_login(browser):
    log_in(browser)
    response = browser.get("/api/v1/session:logout")
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("https://idp.test/oidc/logout")
    assert query_of(location)["post_logout_redirect_uri"] == f"{ORIGIN}/"
    assert browser.get("/api/v1/session").status_code == 401


def test_without_a_provider_login_explains_itself(library, backup):
    browser = make_client(library, backup, None)
    started = browser.get("/api/v1/session:login")
    assert started.status_code == 303
    assert "設定されていません" in query_of(started.headers["location"])["login_error"]


def test_the_login_pages_are_not_api_operations(browser):
    paths = browser.get("/api/v1/openapi.json").json()["paths"]
    assert not [
        path
        for path in paths
        if path.startswith("/api/v1/session:") and path != "/api/v1/session:local"
    ]
