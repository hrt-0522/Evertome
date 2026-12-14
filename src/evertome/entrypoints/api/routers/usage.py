"""本をまたいだ費用（#534）。読むだけ。観測の基盤の問い合わせ（DuckDB で記録をその場で読む）。"""

from dataclasses import asdict
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Query

from evertome.entrypoints.api.deps import Context
from evertome.entrypoints.api.problems import ApiProblem
from evertome.entrypoints.api.schemas.common import Day
from evertome.entrypoints.api.schemas.usage import DailyUsage, DailyUsageList
from evertome.observability.application.usage import daily_usage
from evertome.observability.domain.usage import (
    MAX_DAYS,
    MAX_OFFSET_MINUTES,
    MAX_OFFSET_MINUTES_WEST,
    UsageWindow,
    UsageWindowError,
)

router = APIRouter()


@router.get("/usage/daily")
def get_daily_usage(
    ctx: Context,
    until: Annotated[Day, Query(description="終わりの日（含む。読む人の時差での日）")],
    days: Annotated[
        int, Query(ge=1, le=MAX_DAYS, description="until から遡る日の数（until を含む）")
    ] = 14,
    utc_offset_minutes: Annotated[
        int,
        Query(
            ge=-MAX_OFFSET_MINUTES_WEST,
            le=MAX_OFFSET_MINUTES,
            description="日を区切る時差（分）。日本は 540",
        ),
    ] = 0,
) -> DailyUsageList:
    """日ごと・本ごとのエージェントの費用とトークン（実行と、チャットなどの仕事の両方）。

    期間は until から days 日ぶん（始まりと終わりの順が逆になる指定はできない形にしてある）。
    記録のファイル（spans.jsonl）をその場で DuckDB で読む（ADR 0092・0099）。
    """
    # 暦の初めより前には遡らない（0001-01-01 で止める）
    since = date.min + max(until - date.min - timedelta(days=days - 1), timedelta(0))
    try:
        window = UsageWindow(since, until, utc_offset_minutes)
    except UsageWindowError as error:
        raise ApiProblem(422, "invalid_window", str(error)) from error
    assert ctx.usage is not None
    found = daily_usage(ctx.usage, window)
    return DailyUsageList(days=[DailyUsage(**asdict(day)) for day in found])
