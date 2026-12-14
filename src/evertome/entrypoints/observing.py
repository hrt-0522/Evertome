"""観測の基盤を組み立てる（#503。ADR 0091）。

実行の記録を読む RunTelemetry を、同じ runs/ には同じものを返す（合計と仕事の単位の索引の
キャッシュを効かせる。画面は数秒ごとに読みに来る。#205）。生成のトレースの読み替え
（application/traces.py）には、エンジンの実行の一覧と観測の仕事の単位を合わせて渡す。
"""

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from evertome.observability.adapters.duckdb_queries import SpanQueries
from evertome.observability.adapters.span_files import SpanFiles, SpanFileWriter
from evertome.observability.application.runs import RunTelemetry
from evertome.workflow.runtime.reader import RunReader, shared_reader
from evertome.workflow.tracing.sink import configure_span_sink


def configure_span_files() -> None:
    """エンジンの記録の置き場を、実行のフォルダのファイル（観測の基盤の書き手）にする（#504）。

    プロセスの始め（cli.main）で 1 回呼ぶ。Collector に移ったら、ここで差し替える。
    """
    configure_span_sink(SpanFileWriter)


_shared: dict[Path, RunTelemetry] = {}
_shared_lock = threading.Lock()


def shared_run_telemetry(runs_dir: Path) -> RunTelemetry:
    key = runs_dir.resolve()
    with _shared_lock:
        telemetry = _shared.get(key)
        if telemetry is None:
            telemetry = _shared[key] = RunTelemetry(SpanFiles(key), SpanQueries(key))
        return telemetry


@dataclass(frozen=True)
class RunTraces:
    """本 1 冊の実行（エンジンの記録）と、その仕事の単位（観測）。application/traces.py の口。"""

    reader: RunReader
    telemetry: RunTelemetry

    def list_runs(self) -> list[dict[str, Any]]:
        return self.reader.list_runs()

    def trace_units(self, run_id: str, unit_graphs: frozenset[str]) -> list[dict[str, Any]]:
        return self.telemetry.trace_units(run_id, unit_graphs)

    def unit_spans(self, run_id: str, span_id: str) -> list[dict[str, Any]]:
        return self.telemetry.unit_spans(run_id, span_id)


def run_traces(runs_dir: Path) -> RunTraces:
    return RunTraces(shared_reader(runs_dir), shared_run_telemetry(runs_dir))
