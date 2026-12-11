"""だれの要求か（#151。ADR 0044・docs/design/api.md 5 節）。

人を確かめるのは外の ID 提供元（OpenID Connect）。サーバーは、提供元が出したアクセストークンを
確かめて、ここの Principal（だれが・どのクライアントで・どの範囲を持つか）にする。
エージェントが使うアプリのログイン（domain/agent_login.py）とは別のもの。
"""

from dataclasses import dataclass
from typing import Literal, get_args

Scope = Literal["read", "operate", "admin"]
SCOPES: tuple[Scope, ...] = get_args(Scope)
# どこで確かめたか。token：提供元のアクセストークン、local：この Mac の上の画面
PrincipalKind = Literal["token", "local"]

LOCAL_SUBJECT = "local-screen"


class InvalidTokenError(ValueError):
    """アクセストークンが確かめられない（署名・発行元・宛先・期限のどれかが合わない）。"""


@dataclass(frozen=True)
class Principal:
    subject: str  # 人（かクライアント）の ID（トークンの sub）
    client_id: str | None  # どの入口のクライアントか（トークンの azp か client_id）
    scopes: tuple[Scope, ...]
    kind: PrincipalKind

    def allows(self, scope: Scope) -> bool:
        return scope in self.scopes


def local_screen() -> Principal:
    """この Mac の上の画面（提供元を通さない。2026-12-10 の本人の選択）。範囲は全部。"""
    return Principal(LOCAL_SUBJECT, None, SCOPES, "local")


def scopes_of(claims: dict[str, object]) -> tuple[Scope, ...]:
    """トークンの範囲：scope（空白区切り）と permissions（Auth0 の RBAC）を合わせる。

    知らない名前は捨てる。"""
    names: set[str] = set()
    scope = claims.get("scope")
    if isinstance(scope, str):
        names.update(scope.split())
    permissions = claims.get("permissions")
    if isinstance(permissions, list):
        names.update(item for item in permissions if isinstance(item, str))
    return tuple(scope for scope in SCOPES if scope in names)


class LoginFailedError(ValueError):
    """提供元とのやり取り（コードの交換・取り直し）がうまくいかない。"""


@dataclass(frozen=True)
class TokenSet:
    """提供元から受け取ったトークン（画面のログインでサーバーが持つ。ブラウザには渡さない）。"""

    access_token: str
    expires_in: int  # アクセストークンが使える秒数
    refresh_token: str = ""  # 取り直しに使う（使うたびに入れ替わる）
