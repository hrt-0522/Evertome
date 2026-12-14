"""本をまたいだ、日ごと・本ごとの費用（#534。記録をその場で DuckDB で読む。ADR 0092）。"""

from datetime import date

import pytest

from evertome.contracts import telemetry as semconv
from evertome.observability.adapters.duckdb_queries import UsageQueries
from evertome.observability.adapters.span_files import SpanFileWriter
from evertome.observability.application.usage import daily_usage
from evertome.observability.domain.usage import DailyUsage, UsageWindow, UsageWindowError
from evertome.workflow.tracing import Tracer


def record_agent(folder, started: str, cost: float, tokens: int = 100) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    tracer = Tracer(folder, folder.name, sink=SpanFileWriter(folder))
    root = tracer.start_span("run", semconv.KIND_RUN, start_time=started)
    agent = tracer.start_span(
        "invoke_agent writer", semconv.KIND_AGENT, parent=root, start_time=started
    )
    agent.set_attributes(
        {semconv.COST_USD: cost, semconv.INPUT_TOKENS: tokens, semconv.OUTPUT_TOKENS: 10}
    )
    agent.end()
    tool = tracer.start_span(
        "execute_tool Read", semconv.KIND_TOOL, parent=root, attributes={semconv.COST_USD: 9.0}
    )
    tool.end()
    root.end()


@pytest.fixture
def books(tmp_path):
    books_dir = tmp_path / "books"
    # 日本時間の 12/14 の朝と夜（UTC では 12/13 と 12/14）
    record_agent(books_dir / "alpha" / "runs" / "run-1", "2026-12-14T08:00:00+09:00", 0.5)
    record_agent(books_dir / "alpha" / "runs" / "run-2", "2026-12-14T22:00:00+09:00", 0.25)
    # チャットの仕事の費用も本の費用に入る
    record_agent(books_dir / "alpha" / "jobs" / "job-1", "2026-12-15T10:00:00+09:00", 0.125)
    record_agent(books_dir / "beta" / "runs" / "run-1", "2026-12-14T12:00:00+09:00", 1.0, 50)
    # 本でない置き場（点で始まる）は数えない
    record_agent(books_dir / ".evaluations" / "runs" / "x", "2026-12-14T12:00:00+09:00", 7.0)
    return books_dir


def test_days_are_cut_by_the_readers_offset(books):
    window = UsageWindow(date(2026, 12, 14), date(2026, 12, 15), utc_offset_minutes=540)
    days = daily_usage(UsageQueries(books), window)
    assert days == [
        DailyUsage(
            "2026-12-14",
            "alpha",
            agent_calls=2,
            cost_usd=0.75,
            input_tokens=200,
            output_tokens=20,
            cache_read_tokens=0,
            cache_creation_tokens=0,
        ),
        DailyUsage(
            "2026-12-14",
            "beta",
            agent_calls=1,
            cost_usd=1.0,
            input_tokens=50,
            output_tokens=10,
            cache_read_tokens=0,
            cache_creation_tokens=0,
        ),
        DailyUsage(
            "2026-12-15",
            "alpha",
            agent_calls=1,
            cost_usd=0.125,
            input_tokens=100,
            output_tokens=10,
            cache_read_tokens=0,
            cache_creation_tokens=0,
        ),
    ]


def test_utc_days_split_the_same_records_differently(books):
    window = UsageWindow(date(2026, 12, 13), date(2026, 12, 13))
    days = daily_usage(UsageQueries(books), window)
    assert [(day.date, day.book_id, day.cost_usd) for day in days] == [("2026-12-13", "alpha", 0.5)]


def test_no_records_give_no_days(tmp_path):
    window = UsageWindow(date(2026, 12, 1), date(2026, 12, 31))
    assert daily_usage(UsageQueries(tmp_path / "books"), window) == []


@pytest.mark.parametrize(
    ("since", "until", "offset"),
    [
        (date(2026, 12, 15), date(2026, 12, 14), 0),  # 逆さま
        (date(2025, 1, 1), date(2026, 12, 31), 0),  # 長すぎる
        (date(2026, 12, 1), date(2026, 12, 2), 15 * 60),  # ありえない時差
    ],
)
def test_a_wrong_window_is_refused(since, until, offset):
    with pytest.raises(UsageWindowError):
        UsageWindow(since, until, utc_offset_minutes=offset)
