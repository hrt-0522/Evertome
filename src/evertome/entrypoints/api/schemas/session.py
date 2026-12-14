"""画面のログインの型（#151）。"""

from pydantic import Field

from evertome.entrypoints.api.schemas.common import ApiModel
from evertome.generation.domain.auth import Principal, PrincipalKind, Scope


class SessionInfo(ApiModel):
    """今の要求がだれか。"""

    subject: str = Field(description="人（かクライアント）の ID。この Mac の画面は local-screen")
    client_id: str | None = Field(description="どの入口のクライアントか")
    scopes: list[Scope]
    kind: PrincipalKind = Field(description="token：提供元のトークン、local：この Mac の上の画面")

    @staticmethod
    def of_principal(principal: Principal) -> "SessionInfo":
        return SessionInfo(
            subject=principal.subject,
            client_id=principal.client_id,
            scopes=list(principal.scopes),
            kind=principal.kind,
        )
