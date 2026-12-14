"""本をまたいだ費用の型（#534）。"""

from pydantic import Field

from evertome.entrypoints.api.schemas.common import ApiModel


class DailyUsage(ApiModel):
    """1 日・1 冊ぶんのエージェントの呼び出しの数・費用・トークン。"""

    date: str = Field(description="日（YYYY-MM-DD。utc_offset_minutes の時差で区切る）")
    book_id: str
    agent_calls: int = Field(ge=0, description="エージェントを呼んだ回数")
    cost_usd: float = Field(ge=0, description="費用（USD。サブスクでも API の値段で数えた目安）")
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    cache_read_tokens: int = Field(ge=0)
    cache_creation_tokens: int = Field(ge=0)


class DailyUsageList(ApiModel):
    """期間の中の、日ごと・本ごとの費用（日・本の順。記録のない日と本は入らない）。"""

    days: list[DailyUsage]
