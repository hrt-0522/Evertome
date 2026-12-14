"""約束 2「記録の名前と形」の契約テスト（#502。ADR 0091）。

記録の名前の一覧とスパンの 1 行の形は contracts/telemetry.py が正本で、エンジンも観測の基盤も
ここだけを見る。エンジンが書く spans.jsonl の行がこの形に合うこと、書き出した JSON Schema が
型と合うことを守る。
"""

import json

import jsonschema
import pytest
from pydantic import ValidationError

from evertome.contracts import telemetry
from evertome.contracts.telemetry import SpanRecord, span_record_json_schema
from evertome.entrypoints.contract_schemas import SPAN_RECORD_SCHEMA_PATH, render_json_schema
from evertome.workflow.tracing import Tracer


def written_spans(tmp_path) -> list[dict]:
    tracer = Tracer(tmp_path, "run-1")
    root = tracer.start_span("invoke_workflow book", telemetry.KIND_GRAPH)
    child = tracer.start_span("invoke_agent writer", telemetry.KIND_AGENT, parent=root)
    child.set_attributes({telemetry.AGENT_NAME: "writer", telemetry.COST_USD: 0.5})
    child.add_event(telemetry.EVENT_EDGE_TAKEN, {"edge": "writer→gate"})
    child.end(status="error", error_type="boom")
    root.end()
    lines = (tmp_path / "spans.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


def test_names_have_a_version() -> None:
    assert telemetry.NAMES_VERSION.count(".") == 2
    assert telemetry.SCHEMA_URL.endswith(telemetry.NAMES_VERSION)


def test_spans_written_by_the_engine_fit_the_contract(tmp_path) -> None:
    for line in written_spans(tmp_path):
        record = SpanRecord.model_validate(line)
        assert record.model_dump(mode="json") == line


def test_contract_rejects_an_unknown_status() -> None:
    with pytest.raises(ValidationError):
        SpanRecord.model_validate(
            {
                "trace_id": "a" * 32,
                "span_id": "b" * 16,
                "parent_span_id": None,
                "name": "x",
                "start_time": "2026-12-14T00:00:00+00:00",
                "end_time": None,
                "status": "exploded",
                "attributes": {},
                "events": [],
                "links": [],
            }
        )


def test_schema_file_matches_the_type() -> None:
    assert SPAN_RECORD_SCHEMA_PATH.read_text(encoding="utf-8") == render_json_schema(
        span_record_json_schema()
    )


def test_written_spans_pass_the_schema_file(tmp_path) -> None:
    schema = json.loads(SPAN_RECORD_SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)
    for line in written_spans(tmp_path):
        validator.validate(line)
