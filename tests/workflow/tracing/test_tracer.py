import json

from textbook_creator.workflow.tracing import Tracer, semconv, trace_id_for


def read_spans(run_dir):
    lines = (run_dir / "spans.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


def test_nested_spans_are_written_with_parents(tmp_path):
    tracer = Tracer(tmp_path, "run-1")
    root = tracer.start_span("invoke_workflow book", semconv.KIND_GRAPH)
    child = tracer.start_span("invoke_agent writer", semconv.KIND_AGENT, parent=root)
    child.add_event(semconv.EVENT_EDGE_TAKEN, {"edge": "writer→gate"})
    live = json.loads((tmp_path / "live.json").read_text())
    assert {span["name"] for span in live["open_spans"]} == {
        "invoke_workflow book",
        "invoke_agent writer",
    }
    child.end()
    root.end()
    spans = read_spans(tmp_path)
    assert [span["name"] for span in spans] == [
        "invoke_agent writer",
        "invoke_workflow book",
    ]
    assert spans[0]["parent_span_id"] == spans[1]["span_id"]
    assert spans[0]["trace_id"] == trace_id_for("run-1")
    assert spans[0]["events"][0]["name"] == "edge.taken"
    assert json.loads((tmp_path / "live.json").read_text())["open_spans"] == []


def test_end_all_open_marks_interrupted(tmp_path):
    tracer = Tracer(tmp_path, "run-1")
    root = tracer.start_span("root", semconv.KIND_RUN)
    tracer.start_span("child", semconv.KIND_NODE, parent=root)
    tracer.end_all_open()
    assert [span["status"] for span in read_spans(tmp_path)] == ["interrupted"] * 2


def test_usage_attributes_include_cache_in_input():
    attributes = semconv.usage_attributes(
        {
            "input_tokens": 16,
            "cache_read_input_tokens": 630648,
            "cache_creation_input_tokens": 131836,
            "output_tokens": 16045,
        }
    )
    assert attributes[semconv.INPUT_TOKENS] == 762500
    assert attributes[semconv.OUTPUT_TOKENS] == 16045
