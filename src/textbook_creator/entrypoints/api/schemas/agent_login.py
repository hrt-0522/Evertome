"""アプリのログイン（エージェントが使う長期トークン）の型（#148）。トークンの値は返さない。"""

from pydantic import ConfigDict, Field, field_validator

from textbook_creator.domain.agent_login import API_KEY_PREFIX, LoginState, check_token
from textbook_creator.entrypoints.api.schemas.common import SPACES, ApiModel

# 前後の空白は除いて使う。途中に空白がなく、API キー（従量課金）でないもの
TOKEN_PATTERN = rf"^[{SPACES}]*(?!{API_KEY_PREFIX})[^{SPACES}]+[{SPACES}]*$"


class AgentLoginStatus(ApiModel):
    state: LoginState = Field(
        description="missing：未設定、failed：切れている・使えない、renew_soon：もうすぐ切れる、ok"
    )
    configured: bool = Field(description="トークンを入れてあるか")
    saved_at: str | None = Field(description="トークンを入れた時刻")
    expires_hint: str | None = Field(description="切れる時期の目安（入れた日から 1 年）")
    failed_at: str | None = Field(description="最後にログインで失敗した時刻")
    failure_message: str | None
    checked_at: str | None = Field(description="最後に確かめた時刻")
    check_ok: bool | None = Field(description="確かめた結果（利用枠の上限で分からなければ null）")
    check_message: str | None


class AgentLoginToken(ApiModel):
    """入れるトークン。書き方の誤り（空・途中の空白・API キー）は 422 で、理由を detail に書く。"""

    # 先読み（API キーの頭を断る）を使うので、Python の正規表現で確かめる
    model_config = ConfigDict(extra="forbid", regex_engine="python-re")

    token: str = Field(
        pattern=TOKEN_PATTERN,
        max_length=4096,
        description="claude setup-token で作った長期トークン（API キーは受け付けない）",
    )

    @field_validator("token", mode="before")
    @classmethod
    def usable_token(cls, value: object) -> object:
        """型の書き方より先に確かめ、なぜ使えないかを人向けの一言で返す。"""
        if isinstance(value, str):
            check_token(value)  # 使えなければ LoginTokenError（ValueError）
        return value
