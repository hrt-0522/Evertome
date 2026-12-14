"""外から開いた画面のログイン：認可コード＋PKCE をサーバーが行う（BFF。#283、ADR 0044）。

PKCE の値の作り（code_challenge）は Authlib に任せる。提供元の場所（認可・トークン・ログアウト）は
OpenID Connect の案内（discovery）から引く。受け取ったアクセストークンは、呼ぶ側が
TokenVerifier で確かめる（ここでは中を見ない）。

設定は identity-provider.json の clients.screen（infra/auth0 の server_config）。
"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from authlib.oauth2.rfc7636 import create_s256_code_challenge

from evertome.common.environment import setting
from evertome.generation.adapters.app_data import default_data_dir
from evertome.generation.adapters.auth.oidc import CONFIG_FILE, fetch_json, read_config
from evertome.generation.domain.auth import SCOPES, LoginFailedError, TokenSet

# 求める範囲：人のこと（openid・profile・email）、取り直し（offline_access）、API の範囲の全部。
# 実際に出る範囲は、提供元でクライアントごとに許したものだけ（infra/auth0/clients.tf）
REQUESTED_SCOPES = " ".join(["openid", "profile", "email", "offline_access", *SCOPES])


def post_form(url: str, form: dict[str, str]) -> dict[str, Any]:
    """トークンの窓口に送る（application/x-www-form-urlencoded）。失敗の答えも JSON で返す。"""
    request = urllib.request.Request(  # noqa: S310  https の設定の URL だけ
        url,
        data=urllib.parse.urlencode(form).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        try:
            return json.loads(error.read())
        except ValueError:
            return {"error": f"http_{error.code}"}


@dataclass
class OidcBrowserLogin:
    issuer: str
    client_id: str
    client_secret: str
    audience: str
    fetch: Callable[[str], dict[str, Any]] = fetch_json
    post: Callable[[str, dict[str, str]], dict[str, Any]] = post_form
    discovered: dict[str, Any] = field(default_factory=dict)

    def endpoint(self, name: str) -> str:
        if not self.discovered:
            try:
                url = f"{self.issuer.rstrip('/')}/.well-known/openid-configuration"
                self.discovered = self.fetch(url)
            except (OSError, ValueError) as error:
                raise LoginFailedError(f"提供元の案内を取れませんでした：{error}") from error
        value = self.discovered.get(name)
        return value if isinstance(value, str) else ""

    def authorization_url(self, redirect_uri: str, state: str, code_verifier: str) -> str:
        query = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": redirect_uri,
            "scope": REQUESTED_SCOPES,
            "audience": self.audience,  # Auth0：どの API のトークンを出すか
            "state": state,
            "code_challenge": create_s256_code_challenge(code_verifier),
            "code_challenge_method": "S256",
        }
        return f"{self.endpoint('authorization_endpoint')}?{urllib.parse.urlencode(query)}"

    def exchange(self, code: str, redirect_uri: str, code_verifier: str) -> TokenSet:
        return self.token_request(
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "code_verifier": code_verifier,
            }
        )

    def refresh(self, refresh_token: str) -> TokenSet:
        return self.token_request({"grant_type": "refresh_token", "refresh_token": refresh_token})

    def token_request(self, form: dict[str, str]) -> TokenSet:
        form = {**form, "client_id": self.client_id, "client_secret": self.client_secret}
        try:
            answer = self.post(self.endpoint("token_endpoint"), form)
        except OSError as error:
            raise LoginFailedError(f"提供元に届きませんでした：{error}") from error
        access_token = answer.get("access_token")
        if not isinstance(access_token, str) or not access_token:
            reason = answer.get("error_description") or answer.get("error") or "トークンがない"
            raise LoginFailedError(f"提供元がトークンを出しませんでした：{reason}")
        expires_in = answer.get("expires_in")
        refresh_token = answer.get("refresh_token")
        return TokenSet(
            access_token=access_token,
            expires_in=int(expires_in) if isinstance(expires_in, int | str) else 3600,
            refresh_token=refresh_token if isinstance(refresh_token, str) else "",
        )

    def logout_url(self, return_to: str) -> str:
        """提供元の側のログインも終える場所（OpenID Connect の end_session_endpoint）。"""
        end_session = self.endpoint("end_session_endpoint")
        if not end_session:
            return return_to
        query = {"client_id": self.client_id, "post_logout_redirect_uri": return_to}
        return f"{end_session}?{urllib.parse.urlencode(query)}"


def make_browser_login(
    environ: dict[str, str] | None = None, config_path: Path | None = None
) -> OidcBrowserLogin | None:
    """画面のクライアントが設定されていれば、その BFF のログイン。なければ None（外から開いた
    画面はログインできない。この Mac の上の画面は使える）。"""
    environ = dict(os.environ) if environ is None else environ
    config = read_config(config_path or default_data_dir() / CONFIG_FILE)
    clients = config.get("clients")
    screen = clients.get("screen") if isinstance(clients, dict) else None
    issuer = setting("OIDC_ISSUER", environ) or str(config.get("issuer", ""))
    audience = setting("OIDC_AUDIENCE", environ) or str(config.get("audience", ""))
    if not isinstance(screen, dict) or not issuer or not audience:
        return None
    client_id = str(screen.get("client_id", ""))
    client_secret = str(screen.get("client_secret", ""))
    if not client_id or not client_secret:
        return None
    return OidcBrowserLogin(issuer, client_id, client_secret, audience)
