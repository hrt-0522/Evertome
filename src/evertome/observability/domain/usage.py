"""本をまたいだ、日ごと・本ごとの費用とトークン（#534）。

日は読む人の時差で区切る（同じ記録でも、日本の朝と UTC の前の日は同じ日にならない）。
"""

from dataclasses import dataclass
from datetime import date

MAX_DAYS = 366  # 1 回に問い合わせられる日の数の上限（1 年と少し）
MAX_OFFSET_MINUTES = 14 * 60  # 東への時差の上限（UTC+14:00）
MAX_OFFSET_MINUTES_WEST = 12 * 60  # 西への時差の上限（UTC-12:00）


class UsageWindowError(ValueError):
    """問い合わせる期間か時差がおかしい。"""


@dataclass(frozen=True)
class UsageWindow:
    """問い合わせる期間（since〜until、両端を含む）と、日を区切る時差（分）。"""

    since: date
    until: date
    utc_offset_minutes: int = 0

    def __post_init__(self) -> None:
        if self.until < self.since:
            raise UsageWindowError("終わりの日が始まりの日より前です")
        if (self.until - self.since).days + 1 > MAX_DAYS:
            raise UsageWindowError(f"期間は {MAX_DAYS} 日までです")
        if not -MAX_OFFSET_MINUTES_WEST <= self.utc_offset_minutes <= MAX_OFFSET_MINUTES:
            raise UsageWindowError("時差は -720〜840 分です")


@dataclass(frozen=True)
class DailyUsage:
    """1 日・1 冊ぶんのエージェントの呼び出しの数・費用・トークン。"""

    date: str  # YYYY-MM-DD（読む人の時差で）
    book_id: str
    agent_calls: int
    cost_usd: float
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_creation_tokens: int
