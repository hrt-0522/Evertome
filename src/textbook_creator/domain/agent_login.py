"""エージェントが使うログイン（アプリ専用）の規則。

アプリのエージェントは、ターミナルの claude と同じログインを使わない。本人が `claude setup-token`
で作った長期トークン（サブスクリプションのもの。1 年で切れる）を画面で入れ、アプリ専用の置き場所に
保存して、エージェントを起こすときだけ渡す。ここには、その状態の形と、切れる時期の目安の規則を置く。
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any

# claude setup-token のトークンの有効期間（公式の説明では 1 年）
TOKEN_LIFETIME = timedelta(days=365)
# 切れる時期がこれより近ければ、画面で早めの入れ直しを促す
RENEW_SOON = timedelta(days=30)

# API キー（従量課金）は使わない方針なので、間違えて貼ったときは受け付けない
API_KEY_PREFIX = "sk-ant-api"


class LoginState(StrEnum):
    """ログインの状態の名前。"""

    MISSING = "missing"  # 未設定
    FAILED = "failed"  # 切れている・使えない
    RENEW_SOON = "renew_soon"  # もうすぐ切れる
    OK = "ok"


class LoginTokenError(ValueError):
    """入れようとした値が、長期トークンとして使えない。"""


def check_token(token: str) -> str:
    """貼られた値を確かめて、前後の空白を除いた値を返す。"""
    value = token.strip()
    if not value:
        raise LoginTokenError("トークンが空です")
    if any(character.isspace() for character in value):
        raise LoginTokenError("トークンの途中に空白か改行が入っています。1 行で貼ってください")
    if value.startswith(API_KEY_PREFIX):
        raise LoginTokenError(
            "これは API キー（従量課金）です。claude setup-token で作ったトークンを貼ってください"
        )
    return value


@dataclass(frozen=True)
class LoginStatus:
    """画面に出すログインの状態。トークンの値そのものは持たない。"""

    configured: bool
    saved_at: datetime | None = None
    # 最後にログインで失敗した時刻と、そのときの知らせ（保存より後のものだけ）
    failed_at: datetime | None = None
    failure_message: str | None = None
    # 最後に「確かめる」を押した結果
    checked_at: datetime | None = None
    check_ok: bool | None = None
    check_message: str | None = None

    @property
    def expires_hint(self) -> datetime | None:
        """切れる時期の目安（保存した日から 1 年。作った日はアプリには分からないので目安）。"""
        return self.saved_at + TOKEN_LIFETIME if self.saved_at else None

    def state(self, now: datetime) -> LoginState:
        if not self.configured:
            return LoginState.MISSING
        if self.failed_at is not None:
            return LoginState.FAILED
        expires = self.expires_hint
        if expires is not None and expires - now < RENEW_SOON:
            return LoginState.RENEW_SOON
        return LoginState.OK

    def to_json(self, now: datetime) -> dict[str, Any]:
        def iso(value: datetime | None) -> str | None:
            return value.isoformat() if value else None

        return {
            "state": self.state(now).value,
            "configured": self.configured,
            "saved_at": iso(self.saved_at),
            "expires_hint": iso(self.expires_hint),
            "failed_at": iso(self.failed_at),
            "failure_message": self.failure_message,
            "checked_at": iso(self.checked_at),
            "check_ok": self.check_ok,
            "check_message": self.check_message,
        }
