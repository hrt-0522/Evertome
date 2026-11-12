"""スパンを作り、終わったものを spans.jsonl に追記する。

開いているスパン（実行中のノードやエージェント）は live.json に書き、
ダッシュボードが「いま動いているもの」を出せるようにする。
"""

import hashlib
import secrets
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from textbook_creator.common.files import append_json_line, now_iso, write_json_atomic
from textbook_creator.workflow.tracing import semconv

SpanStatus = Literal["ok", "error", "interrupted", "denied"]
SPANS_FILE = "spans.jsonl"
LIVE_FILE = "live.json"


def trace_id_for(run_id: str) -> str:
    """実行 ID から決まる 32 桁のトレース ID（再開しても同じトレースになる）。"""
    return hashlib.sha256(run_id.encode()).hexdigest()[:32]


@dataclass
class Span:
    tracer: "Tracer" = field(repr=False)
    trace_id: str
    span_id: str
    parent_span_id: str | None
    name: str
    start_time: str
    attributes: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    end_time: str | None = None
    status: SpanStatus | None = None

    @property
    def is_open(self) -> bool:
        return self.end_time is None

    def set_attributes(self, attributes: dict[str, Any]) -> None:
        self.attributes.update(attributes)
        self.tracer.refresh_live()

    def add_event(self, name: str, attributes: dict[str, Any] | None = None) -> None:
        self.events.append({"name": name, "time": now_iso(), "attributes": attributes or {}})
        self.tracer.refresh_live()

    def end(
        self,
        status: SpanStatus = "ok",
        error_type: str | None = None,
        end_time: str | None = None,
    ) -> None:
        if not self.is_open:
            return
        if error_type is not None:
            self.attributes[semconv.ERROR_TYPE] = error_type
        self.end_time = end_time or now_iso()
        self.status = status
        self.tracer.finish(self)

    def to_record(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "name": self.name,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "status": self.status,
            "attributes": self.attributes,
            "events": self.events,
        }


class Tracer:
    def __init__(self, run_dir: Path, run_id: str) -> None:
        self.run_dir = run_dir
        self.trace_id = trace_id_for(run_id)
        self.open_spans: dict[str, Span] = {}
        self.lock = threading.Lock()

    def start_span(
        self,
        name: str,
        kind: str,
        parent: Span | None = None,
        attributes: dict[str, Any] | None = None,
        start_time: str | None = None,
    ) -> Span:
        span = Span(
            tracer=self,
            trace_id=self.trace_id,
            span_id=secrets.token_hex(8),
            parent_span_id=parent.span_id if parent else None,
            name=name,
            start_time=start_time or now_iso(),
            attributes={semconv.KIND: kind, **(attributes or {})},
        )
        with self.lock:
            self.open_spans[span.span_id] = span
        self.refresh_live()
        return span

    def finish(self, span: Span) -> None:
        with self.lock:
            self.open_spans.pop(span.span_id, None)
        append_json_line(self.run_dir / SPANS_FILE, span.to_record())
        self.refresh_live()

    def refresh_live(self) -> None:
        with self.lock:
            records = [span.to_record() for span in self.open_spans.values()]
        write_json_atomic(self.run_dir / LIVE_FILE, {"open_spans": records})

    def end_all_open(self, status: "SpanStatus" = "interrupted") -> None:
        """止めるとき、開いたままのスパンを子から順に閉じる。"""
        with self.lock:
            spans = list(self.open_spans.values())
        for span in reversed(spans):
            span.end(status)
