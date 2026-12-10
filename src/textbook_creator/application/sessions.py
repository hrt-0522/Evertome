"""画面のログインのセッション（#151。ADR 0044）。

ブラウザには推測できない ID だけをクッキー（HttpOnly・SameSite=Strict）で渡し、だれのセッションかは
サーバーのメモリに持つ。サーバーを起こし直すと消えるが、この Mac の画面は自動で取り直す。
外から開いた画面のログイン（提供元のトークンをサーバーが持つ BFF）は #283 でここに足す。
"""

import secrets
import threading
import time
from dataclasses import dataclass, field

from textbook_creator.domain.auth import Principal

SESSION_SECONDS = 30 * 24 * 3600


@dataclass
class Sessions:
    lifetime: float = SESSION_SECONDS
    entries: dict[str, tuple[Principal, float]] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def create(self, principal: Principal) -> str:
        session_id = secrets.token_urlsafe(32)
        with self.lock:
            self.entries[session_id] = (principal, time.monotonic() + self.lifetime)
        return session_id

    def get(self, session_id: str) -> Principal | None:
        with self.lock:
            entry = self.entries.get(session_id)
            if entry is None:
                return None
            principal, expires = entry
            if time.monotonic() >= expires:
                del self.entries[session_id]
                return None
            return principal

    def end(self, session_id: str) -> None:
        with self.lock:
            self.entries.pop(session_id, None)
