"""エンジンの Tracer が、同じスパンを OpenTelemetry にも出す（#334。観測の移り方 2）。

SDK はテストの中で組み立てる（本物では entrypoints/telemetry.py）。
"""

import json
from datetime import datetime
from pathlib import Path

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, StatusCode

from evertome.contracts import telemetry as semconv
from evertome.entrypoints.telemetry import SERVICE, make_provider, wants_export
from evertome.workflow.tracing import Tracer

SOURCE = Path(__file__).resolve().parents[3] / "src" / "evertome"


@pytest.fixture
def exporter() -> InMemorySpanExporter:
    return InMemorySpanExporter()


@pytest.fixture
def tracer(tmp_path, exporter) -> Tracer:
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    otel_tracer = provider.get_tracer(semconv.INSTRUMENTATION_NAME, schema_url=semconv.SCHEMA_URL)
    return Tracer(tmp_path, "run-1", otel_tracer=otel_tracer)


def test_the_same_spans_go_to_spans_jsonl_and_opentelemetry(tmp_path, tracer, exporter):
    root = tracer.start_span("invoke_workflow book", semconv.KIND_GRAPH)
    agent = tracer.start_span(
        "invoke_agent writer",
        semconv.KIND_AGENT,
        parent=root,
        attributes={semconv.AGENT_NAME: "writer", semconv.SKILLS_LOADED: ["a", "b"]},
    )
    agent.add_event(semconv.EVENT_RATE_LIMITED, {"until": "12:00", "detail": {"kind": "5h"}})
    agent.set_attributes({semconv.INPUT_TOKENS: 1200, "graphloop.extra": {"a": 1}})
    agent.end("error", error_type="Timeout")
    root.end()

    records = [json.loads(line) for line in (tmp_path / "spans.jsonl").read_text().splitlines()]
    exported = {span.name: span for span in exporter.get_finished_spans()}
    assert set(exported) == {record["name"] for record in records}

    otel_agent, otel_root = exported["invoke_agent writer"], exported["invoke_workflow book"]
    assert otel_agent.parent is not None
    assert otel_agent.parent.span_id == otel_root.context.span_id
    assert otel_agent.context.trace_id == otel_root.context.trace_id
    assert otel_agent.kind is SpanKind.CLIENT and otel_root.kind is SpanKind.INTERNAL
    assert otel_agent.instrumentation_scope.schema_url == semconv.SCHEMA_URL

    attributes = otel_agent.attributes
    assert attributes[semconv.AGENT_NAME] == "writer"
    assert attributes[semconv.SKILLS_LOADED] == ("a", "b")
    assert attributes[semconv.INPUT_TOKENS] == 1200
    assert json.loads(attributes["graphloop.extra"]) == {"a": 1}  # 入らない形は JSON の文字列
    assert attributes[semconv.ERROR_TYPE] == "Timeout"
    assert attributes[semconv.STATUS] == "error"
    record = next(item for item in records if item["name"] == "invoke_agent writer")
    assert attributes[semconv.RECORD_SPAN_ID] == record["span_id"]
    assert attributes[semconv.RECORD_TRACE_ID] == record["trace_id"]
    assert otel_agent.status.status_code is StatusCode.ERROR
    assert otel_root.status.status_code is StatusCode.OK

    [event] = otel_agent.events
    assert event.name == semconv.EVENT_RATE_LIMITED
    assert json.loads(event.attributes["detail"]) == {"kind": "5h"}

    # 時刻は spans.jsonl と同じ（ミリ秒まで）
    started = datetime.fromisoformat(record["start_time"]).timestamp()
    assert otel_agent.start_time == int(started * 1_000_000) * 1000


def test_interrupted_spans_are_not_errors(tracer, exporter):
    root = tracer.start_span("invoke_workflow book", semconv.KIND_GRAPH)
    tracer.start_span("node write", semconv.KIND_NODE, parent=root)
    tracer.end_all_open()
    spans = exporter.get_finished_spans()
    assert len(spans) == 2
    for span in spans:
        assert span.status.status_code is StatusCode.UNSET
        assert span.attributes[semconv.STATUS] == "interrupted"


def test_without_an_sdk_the_tracer_still_writes_spans_jsonl(tmp_path):
    tracer = Tracer(tmp_path, "run-1")  # 全体の TracerProvider は組み立てていない（何もしない）
    tracer.start_span("invoke_workflow book", semconv.KIND_GRAPH).end()
    assert (tmp_path / "spans.jsonl").read_text().count("\n") == 1


@pytest.mark.parametrize(
    ("environment", "expected"),
    [
        ({}, False),
        ({"OTEL_EXPORTER_OTLP_ENDPOINT": "http://127.0.0.1:4318"}, True),
        ({"OTEL_EXPORTER_OTLP_TRACES_ENDPOINT": "http://x:4318/v1/traces"}, True),
        ({"OTEL_EXPORTER_OTLP_ENDPOINT": "http://x", "OTEL_SDK_DISABLED": "true"}, False),
        ({"OTEL_EXPORTER_OTLP_ENDPOINT": "  "}, False),
    ],
)
def test_send_only_when_an_endpoint_is_set(environment, expected):
    assert wants_export(environment) is expected


def test_the_provider_names_the_tool_and_its_version(exporter):
    provider = make_provider("loop", exporter)
    attributes = provider.resource.attributes
    assert attributes["service.name"] == SERVICE
    assert attributes["service.version"]
    assert attributes["textbook.process.role"] == "loop"
    provider.shutdown()


def test_only_entrypoints_use_the_opentelemetry_sdk():
    """内側は OpenTelemetry の API だけを使う。SDK と送り手を組み立てるのは entrypoints だけ
    （import-linter は外のパッケージの中までは分けられないので、ここで確かめる）。"""
    offenders = [
        path.relative_to(SOURCE).as_posix()
        for path in SOURCE.rglob("*.py")
        if not path.relative_to(SOURCE).as_posix().startswith("entrypoints/")
        and any(
            name in path.read_text(encoding="utf-8")
            for name in ("opentelemetry.sdk", "opentelemetry.exporter")
        )
    ]
    assert offenders == []


def test_a_new_trace_is_a_root_in_opentelemetry_linked_both_ways(tmp_path, tracer, exporter):
    """仕事の単位のトレース（#348）：OpenTelemetry では親のない根にし、呼んだスパンとつなぐ。"""
    root = tracer.start_span("invoke_workflow write", semconv.KIND_RUN)
    caller = tracer.start_span("subgraph chapter", semconv.KIND_NODE, parent=root)
    unit = tracer.start_span(
        "invoke_workflow chapter", semconv.KIND_GRAPH, parent=caller, new_trace=True
    )
    agent = tracer.start_span("invoke_agent writer", semconv.KIND_AGENT, parent=unit)
    for span in (agent, unit, caller, root):
        span.end()

    records = {
        item["name"]: item
        for item in map(json.loads, (tmp_path / "spans.jsonl").read_text().splitlines())
    }
    assert records["invoke_workflow chapter"]["trace_id"] != records["subgraph chapter"]["trace_id"]
    assert (
        records["invoke_agent writer"]["trace_id"] == records["invoke_workflow chapter"]["trace_id"]
    )

    exported = {span.name: span for span in exporter.get_finished_spans()}
    otel_unit, otel_caller = exported["invoke_workflow chapter"], exported["subgraph chapter"]
    assert otel_unit.parent is None
    assert otel_unit.context.trace_id != otel_caller.context.trace_id
    assert exported["invoke_agent writer"].context.trace_id == otel_unit.context.trace_id
    assert [link.context.span_id for link in otel_unit.links] == [otel_caller.context.span_id]
    assert [link.context.span_id for link in otel_caller.links] == [otel_unit.context.span_id]
