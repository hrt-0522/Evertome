"""観測の基盤が、エンジンから渡された記録を実行のフォルダのファイルに書く（#504）。"""

import json

from evertome.contracts import telemetry as semconv
from evertome.observability.adapters.span_files import SpanFileWriter
from evertome.workflow.tracing import Tracer


def test_writer_keeps_the_spans_file_and_the_live_file(tmp_path):
    tracer = Tracer(tmp_path, "run-1", sink=SpanFileWriter(tmp_path))
    root = tracer.start_span("root", semconv.KIND_RUN)
    live = json.loads((tmp_path / "live.json").read_text())
    assert [span["name"] for span in live["open_spans"]] == ["root"]
    root.end()
    lines = (tmp_path / "spans.jsonl").read_text().splitlines()
    assert [json.loads(line)["name"] for line in lines] == ["root"]
    assert json.loads((tmp_path / "live.json").read_text())["open_spans"] == []
