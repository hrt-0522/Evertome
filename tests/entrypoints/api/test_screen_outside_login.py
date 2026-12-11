"""外から開いた画面のログインを、ビルドした画面と Chromium で通す（#283）。

「外から開いた」は、この Mac の上の画面かの判定を外して作る。提供元は偽物で、すぐ許可して
サーバーの戻り先に返す（ブラウザは本当にサーバー → 提供元 → サーバー → 画面と行き来する）。"""

import urllib.parse

import pytest

from textbook_creator.domain.auth import LoginFailedError, TokenSet
from textbook_creator.entrypoints.api.security import RequestGuard

from .conftest import make_token, needs_chromium

pytestmark = needs_chromium


class InstantProvider:
    """ログインの画面を出さずに、すぐ許可して戻す提供元。"""

    def __init__(self, deny: str = ""):
        self.deny = deny
        self.codes: dict[str, str] = {}

    def authorization_url(self, redirect_uri, state, code_verifier):
        if self.deny:
            answer = {"state": state, "error": "access_denied", "error_description": self.deny}
        else:
            code = f"code-{len(self.codes)}"
            self.codes[code] = code_verifier
            answer = {"state": state, "code": code}
        return f"{redirect_uri}?{urllib.parse.urlencode(answer)}"

    def exchange(self, code, redirect_uri, code_verifier):
        if self.codes.pop(code, None) != code_verifier:
            raise LoginFailedError("invalid_grant")
        return TokenSet(make_token(azp="screen"), 3600, "rt")

    def refresh(self, refresh_token):
        raise LoginFailedError("invalid_grant")

    def logout_url(self, return_to):
        return return_to


@pytest.fixture
def from_outside(monkeypatch):
    monkeypatch.setattr(RequestGuard, "is_local", lambda self, request: False)


def test_without_a_provider_the_outside_screen_says_to_use_the_mac(page, server, from_outside):
    server.app.state.api.verifier.metadata = lambda: {}  # 提供元が未設定
    page.goto(server.url)
    page.get_by_text("ログインが要ります").wait_for()
    page.get_by_text("ID 提供元がまだ設定されていない").wait_for()
    assert page.get_by_role("link", name="ログイン").count() == 0


def test_log_in_through_the_provider_and_log_out(page, server, library, from_outside):
    server.app.state.api.browser_login = InstantProvider()
    server.app.state.api.verifier.metadata = lambda: {
        "authorization_servers": ["https://idp.test/"]
    }
    library.create("DevOps 入門", simulate=True, book_id="devops")
    page.goto(f"{server.url}/#/books/devops")
    page.get_by_role("link", name="ログイン").click()
    # 提供元から戻ると、開いていた本の場所に戻る
    page.get_by_role("heading", name="DevOps 入門").wait_for()
    assert urllib.parse.unquote(page.url).endswith("#/books/devops")
    cookies = {cookie["name"]: cookie for cookie in page.context.cookies()}
    assert cookies["textbook_session"]["httpOnly"]
    assert all("eyJ" not in cookie["value"] for cookie in cookies.values())  # トークンはない

    page.get_by_title("ログアウト（ID 提供元のログインも終える）").click()
    page.get_by_text("ログインが要ります").wait_for()


def test_a_denied_login_shows_the_reason(page, server, from_outside):
    server.app.state.api.browser_login = InstantProvider(deny="このアカウントでは使えません")
    server.app.state.api.verifier.metadata = lambda: {
        "authorization_servers": ["https://idp.test/"]
    }
    page.goto(server.url)
    page.get_by_role("link", name="ログイン").click()
    page.get_by_role("alert").get_by_text("このアカウントでは使えません").wait_for()
    assert "login_error" not in page.url  # 理由は 1 回だけ出す
