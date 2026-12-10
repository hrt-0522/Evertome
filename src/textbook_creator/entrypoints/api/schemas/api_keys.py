"""入口の鍵と画面のログインの型（#151）。鍵の値は、発行したときの答えにしか入れない。"""

from pydantic import Field

from textbook_creator.domain.api_keys import ApiKey, ClientKind, Scope
from textbook_creator.entrypoints.api.schemas.common import SPACES, ApiModel

KEY_VALUE_PATTERN = r"^tck_[0-9a-f]{12}_[A-Za-z0-9_-]{32,128}$"


class ApiKeyInfo(ApiModel):
    """鍵の記録（値は入らない）。"""

    id: str
    name: str
    client: ClientKind = Field(description="どの入口の鍵か")
    scopes: list[Scope]
    created_at: str
    expires_at: str | None = Field(description="期限（なければ取り消すまで使える）")
    last_used_at: str | None = Field(description="最後に使った時刻（1 分より細かくは残さない）")
    local_screen: bool = Field(description="この Mac の画面に自動で渡した鍵か")

    @staticmethod
    def of_key(key: ApiKey) -> "ApiKeyInfo":
        return ApiKeyInfo(
            id=key.id,
            name=key.name,
            client=key.client,
            scopes=list(key.scopes),
            created_at=key.created_at,
            expires_at=key.expires_at,
            last_used_at=key.last_used_at,
            local_screen=key.local_screen,
        )


class ApiKeyPage(ApiModel):
    items: list[ApiKeyInfo]
    next_cursor: str | None


class ApiKeyCreate(ApiModel):
    name: str = Field(
        min_length=1,
        max_length=80,
        pattern=rf"^[^{SPACES}](?:.*[^{SPACES}])?$",
        description="鍵の名前",
    )
    client: ClientKind
    scopes: list[Scope] = Field(min_length=1, description="範囲（read・operate・admin）")
    expires_in_days: int | None = Field(
        None, ge=1, le=3650, description="何日で切れるか（なければ取り消すまで使える）"
    )


class CreatedApiKey(ApiModel):
    key: ApiKeyInfo
    value: str = Field(description="鍵の値。この答えにしか入らないので、すぐに控える")


class SessionCreate(ApiModel):
    key: str = Field(pattern=KEY_VALUE_PATTERN, description="入口の鍵の値")


class SessionInfo(ApiModel):
    """今の要求の鍵。"""

    key: ApiKeyInfo
