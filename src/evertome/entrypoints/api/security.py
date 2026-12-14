"""だれの要求か（ID 提供元のアクセストークンか、画面のクッキー）と、その要求を受け付けてよいか
（#151。ADR 0044・docs/design/api.md 5 節）。

- だれか：Tauri・CLI・MCP は `Authorization: Bearer <アクセストークン>`（提供元が出した JWT。
  確かめは adapters/auth/oidc.py）。画面はクッキー（SESSION_COOKIE）。この Mac の上の画面
  （127.0.0.1 から、127.0.0.1・localhost の名前で、中継のヘッダーなし）は、提供元を通さずに
  クッキーを受け取れる。外から開いた画面のログイン（BFF）は #283
- 範囲：読むだけの操作は read、状態を変える操作は operate、エージェントのログイン・本を消す・
  公開は admin（ADMIN_OPERATIONS）。操作ごとに OpenAPI の x-required-scope に書く
- 送り元：クッキーで来た、状態を変える要求は、Origin が受け付ける名前のものでなければ断る
- 名前：Host が受け付ける名前でなければ 421（DNS リバインディングを止める）。既定は
  127.0.0.1 と localhost。Tailscale の名前などは serve の --allow-host で足す
"""

from dataclasses import dataclass
from ipaddress import ip_address
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.routing import APIRoute

from evertome.generation.domain.auth import Scope

SESSION_COOKIE = "evertome_session"
LOCAL_HOSTS = ("127.0.0.1", "localhost")
DEV_SERVER_PORT = 5173  # 画面の開発用サーバー（Vite）
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
# 鍵なしで呼べる操作（生きているか・画面のログイン）
PUBLIC_OPERATIONS = frozenset(
    {"health", "create_local_session", "start_login", "finish_login", "end_login"}
)
# 資源のメタデータ（RFC 9728）。MCP などのクライアントが、どの提供元でログインするかを知る
PROTECTED_RESOURCE_PATH = "/.well-known/oauth-protected-resource"
# admin の範囲が要る操作
ADMIN_OPERATIONS = frozenset(
    {
        "save_agent_login",
        "clear_agent_login",
        "verify_agent_login",
        "delete_book",
        "publish_book",
        "save_publish_settings",
        "set_backup",
        "create_backup_repository",
    }
)
# 中継（Tailscale serve など）を通った要求に付くヘッダー。付いていれば、この Mac の上からではない
FORWARDED_HEADERS = ("forwarded", "x-forwarded-for", "x-forwarded-host", "tailscale-user-login")


def required_scope(route: APIRoute) -> Scope | None:
    """操作に要る範囲。None は鍵なしで呼べる操作。"""
    if route.name in PUBLIC_OPERATIONS:
        return None
    if route.name in ADMIN_OPERATIONS:
        return "admin"
    return "read" if (route.methods or set()) <= SAFE_METHODS else "operate"


@dataclass(frozen=True)
class RequestGuard:
    """受け付ける名前と送り元。port は画面のサーバーが待ち受けるポート。"""

    port: int
    extra_hosts: tuple[str, ...] = ()

    @property
    def hosts(self) -> frozenset[str]:
        return frozenset({*LOCAL_HOSTS, *self.extra_hosts})

    def check_host(self, request: Request) -> bool:
        host = request.headers.get("host", "")
        return hostname(host) in self.hosts

    def origin_allowed(self, origin: str) -> bool:
        parts = urlsplit(origin)
        if parts.scheme not in ("http", "https") or parts.hostname is None:
            return False
        if parts.hostname in LOCAL_HOSTS:
            return parts.port in (self.port, DEV_SERVER_PORT)
        return parts.hostname in self.extra_hosts

    def is_local(self, request: Request) -> bool:
        """この Mac の上のブラウザからの要求か
        （中継を通らず、ループバックから、ローカルの名前で）。"""
        client = request.client.host if request.client else ""
        try:
            loopback = ip_address(client).is_loopback
        except ValueError:
            return False
        if not loopback or any(name in request.headers for name in FORWARDED_HEADERS):
            return False
        return hostname(request.headers.get("host", "")) in LOCAL_HOSTS


def hostname(host: str) -> str:
    """Host ヘッダーの名前の部分（ポートを除く。IPv6 の [::1] にも合わせる）。"""
    return urlsplit(f"//{host}").hostname or ""
