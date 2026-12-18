"""観測の基盤が DuckDB で記録のファイルをその場で読む（#505。ADR 0092）。

今の Python の集計（summarize_run_totals）と同じ答えになることを確かめる。
"""

import duckdb
import pytest

from evertome.contracts import telemetry as semconv
from evertome.observability.adapters.duckdb_queries import SpanQueries, open_reader
from evertome.observability.adapters.span_files import SpanFiles, SpanFileWriter
from evertome.observability.domain.aggregation import summarize_run_totals
from evertome.workflow.tracing import Tracer


def record_run(runs_dir, run_id: str, cost: float, failed: bool) -> None:
    folder = runs_dir / run_id
    folder.mkdir(parents=True)
    tracer = Tracer(folder, run_id, sink=SpanFileWriter(folder))
    root = tracer.start_span("run", semconv.KIND_RUN, start_time="2026-12-14T00:00:00+09:00")
    agent = tracer.start_span(
        "invoke_agent writer",
        semconv.KIND_AGENT,
        parent=root,
        attributes={semconv.AGENT_NAME: "writer"},
        start_time="2026-12-14T00:00:00+09:00",
    )
    agent.set_attributes(
        {
            semconv.COST_USD: cost,
            semconv.INPUT_TOKENS: 1200,
            semconv.OUTPUT_TOKENS: 340,
            semconv.CACHE_READ_TOKENS: 1000,
        }
    )
    agent.end(status="error" if failed else "ok", end_time="2026-12-14T00:01:30.250000+09:00")
    wait = tracer.start_span(
        "wait", semconv.KIND_WAIT, parent=root, start_time="2026-12-14T00:02:00+09:00"
    )
    wait.end(end_time="2026-12-14T00:12:00+09:00")
    tool = tracer.start_span(
        "execute_tool Read", semconv.KIND_TOOL, parent=root, attributes={semconv.COST_USD: 9.0}
    )
    tool.end()
    root.end(end_time="2026-12-14T00:13:00+09:00")


def test_run_totals_match_the_python_totals(tmp_path):
    runs_dir = tmp_path / "runs"
    record_run(runs_dir, "run-a", 0.5, failed=False)
    record_run(runs_dir, "run-b", 1.25, failed=True)
    (runs_dir / "run-empty").mkdir()
    files = SpanFiles(runs_dir)
    totals = SpanQueries(runs_dir).run_totals()
    assert set(totals) == {"run-a", "run-b"}
    for run_id in ("run-a", "run-b"):
        expected = summarize_run_totals(files.finished_spans(run_id))
        assert totals[run_id] == pytest.approx(expected)


def test_a_half_written_last_line_is_left_out(tmp_path):
    runs_dir = tmp_path / "runs"
    record_run(runs_dir, "run-a", 0.5, failed=False)
    with (runs_dir / "run-a" / "spans.jsonl").open("a", encoding="utf-8") as spans:
        spans.write('{"trace_id": "abc", "name": "invoke_ag')
    totals = SpanQueries(runs_dir).run_totals()
    assert totals["run-a"]["count"] == 1


def test_no_records_gives_no_totals(tmp_path):
    assert SpanQueries(tmp_path / "runs").run_totals() == {}


def test_the_reader_cannot_read_outside_the_records(tmp_path):
    outside = tmp_path / "secret.txt"
    outside.write_text("secret", encoding="utf-8")
    (tmp_path / "runs").mkdir()
    connection = open_reader(tmp_path / "runs")
    with pytest.raises(duckdb.PermissionException):
        connection.execute("select * from read_text(?)", [str(outside)]).fetchall()


def test_totals_by_run_counts_again_only_when_records_change(tmp_path, monkeypatch):
    from evertome.observability.application.runs import RunTelemetry

    runs_dir = tmp_path / "runs"
    record_run(runs_dir, "run-a", 0.5, failed=False)
    queries = SpanQueries(runs_dir)
    calls: list[int] = []
    original = SpanQueries.run_totals

    def counting(self):
        calls.append(1)
        return original(self)

    monkeypatch.setattr(SpanQueries, "run_totals", counting)
    telemetry = RunTelemetry(SpanFiles(runs_dir), queries)
    first = telemetry.totals_by_run(["run-a", "run-new"])
    telemetry.totals_by_run(["run-a", "run-new"])
    assert len(calls) == 1
    assert first["run-new"]["count"] == 0 and first["run-a"]["count"] == 1
    record_run(runs_dir, "run-b", 1.0, failed=False)
    assert telemetry.totals_by_run(["run-b"])["run-b"]["count"] == 1
    assert len(calls) == 2


def test_missing_usage_is_distinct_from_measured_zero(tmp_path):
    folder = tmp_path / "run"
    folder.mkdir()
    tracer = Tracer(folder, "run", sink=SpanFileWriter(folder))
    agent = tracer.start_span("writer", semconv.KIND_AGENT)
    agent.set_attributes({semconv.INPUT_TOKENS: 0})
    agent.end()
    row = SpanQueries(tmp_path).run_totals(preserve_missing=True)["run"]
    assert row[semconv.INPUT_TOKENS] == 0
    assert row[semconv.OUTPUT_TOKENS] is None
