"""提供元（OpenID Connect）が出したアクセストークン（JWT）を確かめる（#151。ADR 0044）。

確かめは自作しない。署名・発行元（iss）・宛先（aud）・期限（exp・nbf）は joserfc
（Authlib の JOSE の部品）に任せる。署名の鍵は提供元の JWKS から取る。
知らない鍵 ID（kid）が来たら取り直す（提供元が鍵を替えたとき）。
取り直しは REFRESH_INTERVAL に 1 回まで。

設定は、アプリのデータの場所の identity-provider.json（infra/auth0 の server_config を
書き出したもの。docs/operations/identity-provider.md）。環境変数があればそちらを使う：
- EVERTOME_OIDC_ISSUER：提供元。末尾の / まで書く（例 https://<テナント>.auth0.com/）
- EVERTOME_OIDC_AUDIENCE：API の識別子
- EVERTOME_OIDC_JWKS_URL：JWKS の場所（なければ提供元の案内 discovery から引く）
提供元がなければ、トークンは全部断る（この Mac の画面だけ使える）。
"""

import json
import os
import threading
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from joserfc import jwt
from joserfc.errors import InvalidKeyIdError, JoseError
from joserfc.jwk import KeySet

from evertome.common.environment import setting
from evertome.generation.adapters.app_data import default_data_dir
from evertome.generation.domain.auth import SCOPES, InvalidTokenError, Principal, scopes_of

CONFIG_FILE = "identity-provider.json"
ALGORITHMS = ["RS256", "ES256"]
REFRESH_INTERVAL = 60.0  # JWKS を取り直す間隔の下限（秒）
LEEWAY = 30  # 時計のずれを許す秒数


def fetch_json(url: str) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=10) as response:  # noqa: S310  https の設定の URL だけ
        return json.loads(response.read())


@dataclass
class OidcTokenVerifier:
    issuer: str
    audience: str
    jwks_url: str = ""  # 空なら、提供元の OpenID Connect の案内（discovery）から引く
    fetch: Callable[[str], dict[str, Any]] = fetch_json
    keys: KeySet | None = None
    fetched_at: float = 0.0
    lock: threading.Lock = field(default_factory=threading.Lock)

    def key_set(self, refresh: bool = False) -> KeySet:
        with self.lock:
            stale = time.monotonic() - self.fetched_at >= REFRESH_INTERVAL
            if self.keys is None or (refresh and stale):
                if not self.jwks_url:
                    discovery = f"{self.issuer.rstrip('/')}/.well-known/openid-configuration"
                    self.jwks_url = str(self.fetch(discovery)["jwks_uri"])
                self.keys = KeySet.import_key_set(self.fetch(self.jwks_url))  # type: ignore[arg-type]
                self.fetched_at = time.monotonic()
            return self.keys

    def decode(self, token: str) -> jwt.Token:
        try:
            return jwt.decode(token, self.key_set(), algorithms=ALGORITHMS)
        except InvalidKeyIdError:  # 知らない鍵 ID：提供元が鍵を替えたかもしれないので、1 回取り直す
            return jwt.decode(token, self.key_set(refresh=True), algorithms=ALGORITHMS)

    def verify(self, token: str) -> Principal:
        try:
            decoded = self.decode(token)
            registry = jwt.JWTClaimsRegistry(
                leeway=LEEWAY,
                iss={"essential": True, "value": self.issuer},
                aud={"essential": True, "value": self.audience},
                exp={"essential": True},
                sub={"essential": True},
            )
            registry.validate(decoded.claims)
        except (JoseError, ValueError) as error:
            raise InvalidTokenError(str(error)) from error
        except (OSError, KeyError) as error:  # 提供元に届かない・案内に jwks_uri がない
            raise InvalidTokenError(f"提供元の公開鍵を取れませんでした：{error}") from error
        claims = decoded.claims
        client = claims.get("azp") or claims.get("client_id")
        return Principal(
            subject=str(claims["sub"]),
            client_id=str(client) if client else None,
            scopes=scopes_of(claims),
            kind="token",
        )

    def metadata(self) -> dict[str, Any]:
        return {"authorization_servers": [self.issuer], "scopes_supported": list(SCOPES)}


class NoTokenVerifier:
    """提供元を設定していないとき。トークンは全部断る。"""

    def verify(self, token: str) -> Principal:
        raise InvalidTokenError("ID 提供元が設定されていません（EVERTOME_OIDC_ISSUER）")

    def metadata(self) -> dict[str, Any]:
        return {}


def read_config(path: Path) -> dict[str, Any]:
    """identity-provider.json（なければ空）。壊れていれば起動を止める（黙って守りを外さない）。"""
    if not path.exists():
        return {}
    config = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError(f"{path} の形が違います（JSON のオブジェクトにする）")
    return config


def make_verifier(
    environ: dict[str, str] | None = None, config_path: Path | None = None
) -> OidcTokenVerifier | NoTokenVerifier:
    environ = dict(os.environ) if environ is None else environ
    config = read_config(config_path or default_data_dir() / CONFIG_FILE)
    issuer = setting("OIDC_ISSUER", environ) or str(config.get("issuer", ""))
    audience = setting("OIDC_AUDIENCE", environ) or str(config.get("audience", ""))
    jwks_url = setting("OIDC_JWKS_URL", environ) or str(config.get("jwks_url", ""))
    if not issuer or not audience:
        return NoTokenVerifier()
    return OidcTokenVerifier(issuer, audience, jwks_url)
