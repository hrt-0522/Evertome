"""入口の鍵（#151。docs/design/api.md 5 節）。

鍵は入口（画面・デスクトップ・スマホ・CLI・MCP）ごとに発行し、名前・入口の種類・範囲・期限・
最後に使った時刻を持つ。サーバーには鍵の値のハッシュだけを残し、値は発行したときに 1 回だけ返す。
エージェントが使うアプリのログイン（domain/agent_login.py）とは別のもの。
"""

import hashlib
import re
import secrets
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from typing import Any, Literal, get_args

Scope = Literal["read", "operate", "admin"]
SCOPES: tuple[Scope, ...] = get_args(Scope)
ClientKind = Literal["web", "desktop", "mobile", "cli", "mcp"]
CLIENT_KINDS: tuple[ClientKind, ...] = get_args(ClientKind)

KEY_PREFIX = "tck"
KEY_ID_PATTERN = re.compile(r"^[0-9a-f]{12}$")
# 鍵の値：tck_<ID>_<秘密>。ID で記録を探し、秘密のハッシュを比べる
KEY_PATTERN = re.compile(rf"^{KEY_PREFIX}_([0-9a-f]{{12}})_([A-Za-z0-9_-]{{32,128}})$")


def hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def new_secret() -> tuple[str, str, str]:
    """新しい鍵の ID・秘密・値。"""
    key_id = secrets.token_hex(6)
    secret = secrets.token_urlsafe(32)
    return key_id, secret, f"{KEY_PREFIX}_{key_id}_{secret}"


def split_key(value: str) -> tuple[str, str] | None:
    match = KEY_PATTERN.match(value)
    return (match.group(1), match.group(2)) if match else None


@dataclass(frozen=True)
class ApiKey:
    id: str
    name: str
    client: ClientKind
    scopes: tuple[Scope, ...]
    secret_hash: str
    created_at: str
    expires_at: str | None = None
    last_used_at: str | None = None
    # この Mac の画面に自動で渡す鍵（1 つだけ。渡し直すたびに秘密を替える）
    local_screen: bool = False

    def allows(self, scope: Scope) -> bool:
        return scope in self.scopes

    def expired(self, now: datetime) -> bool:
        return self.expires_at is not None and datetime.fromisoformat(self.expires_at) <= now

    def matches(self, secret: str) -> bool:
        return secrets.compare_digest(self.secret_hash, hash_secret(secret))

    def used(self, moment: str) -> "ApiKey":
        return replace(self, last_used_at=moment)

    def to_json(self) -> dict[str, Any]:
        data = asdict(self)
        data["scopes"] = list(self.scopes)
        return data

    @staticmethod
    def from_json(data: dict[str, Any]) -> "ApiKey":
        return ApiKey(**{**data, "scopes": tuple(data["scopes"])})
