"""本をまたいだ費用の問い（#534）。読む元は口で受け取る（今は spans.jsonl、#381 のあとは
Collector の日付ごとのファイル）。"""

from evertome.observability.domain.ports import DailyUsageQuery
from evertome.observability.domain.usage import DailyUsage, UsageWindow


def daily_usage(query: DailyUsageQuery, window: UsageWindow) -> list[DailyUsage]:
    """期間の中の、日ごと・本ごとの費用（日・本の順）。"""
    return sorted(query.daily(window), key=lambda usage: (usage.date, usage.book_id))
