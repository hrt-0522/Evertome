"""エンジンは記録を口（SpanSink）に渡すだけ（#504。ADR 0091）。置き場は知らない。"""

import pytest

from evertome.contracts import telemetry as semconv
from evertome.workflow.tracing import Tracer
from evertome.workflow.tracing import sink as sink_module


class RecordingSink:
    def __init__(self) -> None:
        self.finished_records: list[dict] = []
        self.open_snapshots: list[list[dict]] = []

    def finished(self, record: dict) -> None:
        self.finished_records.append(record)

    def open_spans_changed(self, records: list[dict]) -> None:
        self.open_snapshots.append(records)


def test_tracer_hands_records_to_the_sink_and_writes_no_files(tmp_path):
    sink = RecordingSink()
    tracer = Tracer(tmp_path, "run-1", sink=sink)
    root = tracer.start_span("root", semconv.KIND_RUN)
    root.end()
    assert [record["name"] for record in sink.finished_records] == ["root"]
    assert [span["name"] for span in sink.open_snapshots[0]] == ["root"]
    assert sink.open_snapshots[-1] == []
    assert list(tmp_path.iterdir()) == []


def test_tracer_uses_the_configured_sink(tmp_path, monkeypatch):
    sinks: dict = {}

    def factory(folder):
        return sinks.setdefault(folder, RecordingSink())

    monkeypatch.setattr(sink_module, "_factory", None)
    sink_module.configure_span_sink(factory)
    Tracer(tmp_path, "run-1").start_span("root", semconv.KIND_RUN).end()
    assert sinks[tmp_path].finished_records[0]["name"] == "root"


def test_an_unconfigured_sink_is_refused_loudly(tmp_path, monkeypatch):
    monkeypatch.setattr(sink_module, "_factory", None)
    with pytest.raises(RuntimeError):
        Tracer(tmp_path, "run-1")
