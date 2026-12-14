"""画面のログインのセッション（#151・#283。ADR 0044）。

ブラウザには推測できない ID だけをクッキー（HttpOnly・SameSite=Strict）で渡し、だれのセッションかは
サーバーのメモリに持つ。サーバーを起こし直すと消えるが、この Mac の画面は自動で取り直し、外から
開いた画面はもう一度ログインする。

外から開いた画面（BFF）のセッションは、提供元のトークンをサーバーが持つ。アクセストークンの期限が
来たら、リフレッシュトークンで取り直す（renew）。取り直せなければ（提供元で取り消された・切れた）
セッションを終える。ログインの途中の状態（state と PKCE の値）は PendingLogins に 10 分だけ持つ。
"""

import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from evertome.generation.domain.auth import LoginFailedError, Principal

SESSION_SECONDS = 30 * 24 * 3600
PENDING_LOGIN_SECONDS = 600

# リフレッシュトークンから、新しいだれか・使える秒数・新しいリフレッシュトークンを作る
Renew = Callable[[str], tuple[Principal, int, str]]


@dataclass
class Session:
    principal: Principal
    expires: float  # time.monotonic() の時刻
    refresh_token: str = ""


@dataclass
class Sessions:
    lifetime: float = SESSION_SECONDS
    renew: Renew | None = None
    clock: Callable[[], float] = time.monotonic
    entries: dict[str, Session] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def create(
        self, principal: Principal, seconds: float | None = None, refresh_token: str = ""
    ) -> str:
        session_id = secrets.token_urlsafe(32)
        expires = self.clock() + (self.lifetime if seconds is None else seconds)
        with self.lock:
            self.entries[session_id] = Session(principal, expires, refresh_token)
        return session_id

    def get(self, session_id: str) -> Principal | None:
        with self.lock:
            session = self.entries.get(session_id)
            if session is None:
                return None
            if self.clock() < session.expires:
                return session.principal
            if not (session.refresh_token and self.renew):
                del self.entries[session_id]
                return None
            # 取り直すあいだはロックを持つ（入れ替わるリフレッシュトークンを 2 回使わない）
            try:
                principal, seconds, refresh_token = self.renew(session.refresh_token)
            except (LoginFailedError, ValueError):
                del self.entries[session_id]
                return None
            self.entries[session_id] = Session(
                principal, self.clock() + seconds, refresh_token or session.refresh_token
            )
            return principal

    def end(self, session_id: str) -> None:
        with self.lock:
            self.entries.pop(session_id, None)


@dataclass(frozen=True)
class PendingLogin:
    code_verifier: str
    redirect_uri: str
    return_to: str
    expires: float


@dataclass
class PendingLogins:
    """提供元に飛んでから戻るまでの途中の状態。state で引き、1 回だけ使える。"""

    lifetime: float = PENDING_LOGIN_SECONDS
    clock: Callable[[], float] = time.monotonic
    entries: dict[str, PendingLogin] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def start(self, redirect_uri: str, return_to: str) -> tuple[str, PendingLogin]:
        state = secrets.token_urlsafe(32)
        pending = PendingLogin(
            code_verifier=secrets.token_urlsafe(64),  # 43〜128 文字（RFC 7636）
            redirect_uri=redirect_uri,
            return_to=return_to,
            expires=self.clock() + self.lifetime,
        )
        with self.lock:
            now = self.clock()
            self.entries = {key: item for key, item in self.entries.items() if item.expires > now}
            self.entries[state] = pending
        return state, pending

    def finish(self, state: str) -> PendingLogin | None:
        with self.lock:
            pending = self.entries.pop(state, None)
        if pending is None or self.clock() >= pending.expires:
            return None
        return pending


def safe_return_path(value: str | None) -> str:
    """ログインのあとに戻る場所。この画面の中の場所（/ で始まる）だけを許す（よそへ飛ばさない）。"""
    if not value or not value.startswith("/") or value.startswith("//") or "\\" in value:
        return "/"
    if any(ord(character) < 0x20 for character in value):
        return "/"
    return value
