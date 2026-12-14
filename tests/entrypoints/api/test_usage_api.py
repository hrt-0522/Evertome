"""本をまたいだ、日ごと・本ごとの費用の API（#534）。"""

from evertome.contracts import telemetry as semconv
from evertome.observability.adapters.span_files import SpanFileWriter
from evertome.workflow.tracing import Tracer


def record_agent(folder, started: str, cost: float) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    tracer = Tracer(folder, folder.name, sink=SpanFileWriter(folder))
    agent = tracer.start_span("invoke_agent writer", semconv.KIND_AGENT, start_time=started)
    agent.set_attributes({semconv.COST_USD: cost, semconv.INPUT_TOKENS: 10})
    agent.end()


def test_daily_usage_adds_up_each_book_per_day(client, library):
    book = library.create("費用の本", simulate=True, book_id="cost-book")
    record_agent(book.paths.runs_dir / "run-1", "2026-12-14T08:00:00+09:00", 0.5)
    record_agent(book.paths.runs_dir / "run-2", "2026-12-14T09:00:00+09:00", 0.25)
    response = client.get(
        "/api/v1/usage/daily",
        params={"until": "2026-12-15", "days": 2, "utc_offset_minutes": 540},
    )
    assert response.status_code == 200
    assert response.json()["days"] == [
        {
            "date": "2026-12-14",
            "book_id": "cost-book",
            "agent_calls": 2,
            "cost_usd": 0.75,
            "input_tokens": 20,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_creation_tokens": 0,
        }
    ]


def test_too_many_days_is_a_problem(client):
    response = client.get("/api/v1/usage/daily", params={"until": "2026-12-14", "days": 400})
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
