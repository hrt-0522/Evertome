"""外から開いた画面のログインの、提供元とのやり取り（adapters/auth/browser_login.py。#283）。

提供元の案内とトークンの窓口は偽物（外に出ない）。"""

import json
import urllib.parse

import pytest
from authlib.oauth2.rfc7636 import create_s256_code_challenge

from evertome.generation.adapters.auth.browser_login import (
    REQUESTED_SCOPES,
    OidcBrowserLogin,
    make_browser_login,
)
from evertome.generation.domain.auth import LoginFailedError

ISSUER = "https://idp.test/"
DISCOVERY = {
    "issuer": ISSUER,
    "authorization_endpoint": "https://idp.test/authorize",
    "token_endpoint": "https://idp.test/oauth/token",
    "end_session_endpoint": "https://idp.test/oidc/logout",
}


class FakeTokenEndpoint:
    def __init__(self, answer):
        self.answer = answer
        self.sent: list[tuple[str, dict[str, str]]] = []

    def __call__(self, url, form):
        self.sent.append((url, form))
        return self.answer


def login(answer=None, discovery=DISCOVERY) -> tuple[OidcBrowserLogin, FakeTokenEndpoint]:
    endpoint = FakeTokenEndpoint(answer or {})
    browser_login = OidcBrowserLogin(
        ISSUER,
        "screen-client",
        "screen-secret",
        "https://textbook.test/api/v1",
        fetch=lambda url: dict(discovery),
        post=endpoint,
    )
    return browser_login, endpoint


def test_the_authorization_url_carries_pkce_state_and_the_api_audience():
    browser_login, _ = login()
    verifier = "v" * 64
    url = browser_login.authorization_url(
        "http://127.0.0.1:8765/api/v1/session:callback", "st", verifier
    )
    base, _, query = url.partition("?")
    params = dict(urllib.parse.parse_qsl(query))
    assert base == "https://idp.test/authorize"
    assert params == {
        "response_type": "code",
        "client_id": "screen-client",
        "redirect_uri": "http://127.0.0.1:8765/api/v1/session:callback",
        "scope": REQUESTED_SCOPES,
        "audience": "https://textbook.test/api/v1",
        "state": "st",
        "code_challenge": create_s256_code_challenge(verifier),
        "code_challenge_method": "S256",
    }
    assert "offline_access" in params["scope"].split()  # 取り直しのリフレッシュトークンを求める
    assert verifier not in url  # PKCE の元の値は提供元に飛ばさない（トークンの交換のときだけ送る）


def test_exchanging_the_code_sends_the_verifier_and_the_client_secret():
    browser_login, endpoint = login(
        {"access_token": "at", "expires_in": 3600, "refresh_token": "rt"}
    )
    tokens = browser_login.exchange("the-code", "http://x/cb", "the-verifier")
    assert (tokens.access_token, tokens.expires_in, tokens.refresh_token) == ("at", 3600, "rt")
    assert endpoint.sent == [
        (
            "https://idp.test/oauth/token",
            {
                "grant_type": "authorization_code",
                "code": "the-code",
                "redirect_uri": "http://x/cb",
                "code_verifier": "the-verifier",
                "client_id": "screen-client",
                "client_secret": "screen-secret",
            },
        )
    ]


def test_refresh_uses_the_refresh_token():
    browser_login, endpoint = login({"access_token": "at2", "expires_in": "60"})
    tokens = browser_login.refresh("rt")
    assert (tokens.access_token, tokens.expires_in, tokens.refresh_token) == ("at2", 60, "")
    assert endpoint.sent[0][1]["grant_type"] == "refresh_token"
    assert endpoint.sent[0][1]["refresh_token"] == "rt"


def test_an_error_answer_from_the_provider_is_a_login_failure():
    browser_login, _ = login(
        {"error": "invalid_grant", "error_description": "Unknown or invalid refresh token."}
    )
    with pytest.raises(LoginFailedError, match="invalid refresh token"):
        browser_login.refresh("old")


def test_an_unreachable_provider_is_a_login_failure():
    def unreachable(url):
        raise OSError("connection refused")

    browser_login = OidcBrowserLogin(ISSUER, "c", "s", "a", fetch=unreachable)
    with pytest.raises(LoginFailedError, match="案内を取れませんでした"):
        browser_login.authorization_url("http://x/cb", "st", "v" * 64)


def test_logout_ends_the_provider_login_when_it_can():
    browser_login, _ = login()
    url = browser_login.logout_url("http://127.0.0.1:8765/")
    base, _, query = url.partition("?")
    assert base == "https://idp.test/oidc/logout"
    assert dict(urllib.parse.parse_qsl(query)) == {
        "client_id": "screen-client",
        "post_logout_redirect_uri": "http://127.0.0.1:8765/",
    }
    without, _ = login(
        discovery={k: v for k, v in DISCOVERY.items() if k != "end_session_endpoint"}
    )
    assert without.logout_url("http://127.0.0.1:8765/") == "http://127.0.0.1:8765/"


def test_the_screen_client_comes_from_the_config_file(tmp_path):
    config = tmp_path / "identity-provider.json"
    assert make_browser_login({}, config) is None
    settings = {"issuer": ISSUER, "audience": "aud", "clients": {"cli": {"client_id": "c"}}}
    config.write_text(json.dumps(settings), encoding="utf-8")
    assert make_browser_login({}, config) is None  # 画面のクライアントがない
    settings["clients"]["screen"] = {"client_id": "sc", "client_secret": ""}
    config.write_text(json.dumps(settings), encoding="utf-8")
    assert make_browser_login({}, config) is None  # 秘密が空（Terraform で読めなかった）
    settings["clients"]["screen"]["client_secret"] = "ss"
    config.write_text(json.dumps(settings), encoding="utf-8")
    browser_login = make_browser_login({}, config)
    assert browser_login is not None
    assert (browser_login.issuer, browser_login.audience, browser_login.client_id) == (
        ISSUER,
        "aud",
        "sc",
    )
