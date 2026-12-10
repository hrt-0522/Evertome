"""入口の鍵の発行・一覧・取り消しと、要求の鍵を確かめること（#151。docs/design/api.md 5 節）。"""

import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from textbook_creator.domain.api_keys import (
    SCOPES,
    ApiKey,
    ClientKind,
    Scope,
    hash_secret,
    new_secret,
    split_key,
)
from textbook_creator.domain.ports import ApiKeyRepository

LOCAL_SCREEN_NAME = "この Mac の画面"
LOCAL_SCREEN_DAYS = 30
# 最後に使った時刻は、この間隔より細かくは書かない（読むたびに書くと、ファイルへの書き込みが増える）
LAST_USED_RESOLUTION = timedelta(minutes=1)


class ApiKeyMissingError(LookupError):
    pass


def now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class IssuedKey:
    """発行した鍵。value は、このときにしか返さない。"""

    key: ApiKey
    value: str


@dataclass
class ApiKeys:
    store: ApiKeyRepository
    lock: threading.Lock = field(default_factory=threading.Lock)

    def list(self) -> list[ApiKey]:
        return self.store.keys()

    def issue(
        self,
        name: str,
        client: ClientKind,
        scopes: tuple[Scope, ...],
        expires_in_days: int | None = None,
        local_screen: bool = False,
    ) -> IssuedKey:
        key_id, secret, value = new_secret()
        created = now()
        key = ApiKey(
            id=key_id,
            name=name,
            client=client,
            scopes=tuple(scope for scope in SCOPES if scope in scopes),  # 並びをそろえる
            secret_hash=hash_secret(secret),
            created_at=created.isoformat(timespec="seconds"),
            expires_at=(
                (created + timedelta(days=expires_in_days)).isoformat(timespec="seconds")
                if expires_in_days
                else None
            ),
            local_screen=local_screen,
        )
        with self.lock:
            self.store.save([*self.store.keys(), key])
        return IssuedKey(key, value)

    def revoke(self, key_id: str) -> None:
        with self.lock:
            keys = self.store.keys()
            if not any(key.id == key_id for key in keys):
                raise ApiKeyMissingError(key_id)
            self.store.save([key for key in keys if key.id != key_id])

    def local_screen_key(self) -> IssuedKey:
        """この Mac の画面に渡す鍵。前に渡したものは取り消し、新しい秘密で作り直す
        （1 つだけ持つ）。"""
        with self.lock:
            self.store.save([key for key in self.store.keys() if not key.local_screen])
        return self.issue(
            LOCAL_SCREEN_NAME, "web", SCOPES, expires_in_days=LOCAL_SCREEN_DAYS, local_screen=True
        )

    def authenticate(self, value: str) -> ApiKey | None:
        """鍵の値から記録を探す。ない・違う・期限切れなら None。使った時刻を残す。"""
        parts = split_key(value)
        if parts is None:
            return None
        key_id, secret = parts
        moment = now()
        key = next((key for key in self.store.keys() if key.id == key_id), None)
        if key is None or not key.matches(secret) or key.expired(moment):
            return None
        last = datetime.fromisoformat(key.last_used_at) if key.last_used_at else None
        if last is None or moment - last >= LAST_USED_RESOLUTION:
            key = key.used(moment.isoformat(timespec="seconds"))
            with self.lock:
                self.store.save([key if item.id == key.id else item for item in self.store.keys()])
        return key
