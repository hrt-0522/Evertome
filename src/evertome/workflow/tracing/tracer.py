"""スパンを作り、終わったものと開いているものを口（SpanSink）に渡す。OpenTelemetry にも出す。

置き場（spans.jsonl と live.json）はエンジンでなく観測の基盤が持ち、entrypoints が差し込む
（#504。ADR 0091）。開いているスパンは、ダッシュボードが「いま動いているもの」を出すのに使う。

OpenTelemetry へは API だけを使う（#334。docs/design/observability.md の移り方 2）。SDK と送り先は
entrypoints/telemetry.py が組み立てる。組み立てていなければ、API は何もしない。
spans.jsonl と live.json は、画面が移り終えるまで両方書く（移り方 5 でやめる）。
"""

import hashlib
import json
import secrets
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

from evertome.common.files import now_iso
from evertome.contracts import telemetry as semconv
from evertome.contracts.telemetry import SpanStatus
from evertome.workflow.tracing.sink import SpanSink, span_sink_for

# 外のサービス（モデル）を呼ぶスパン。OpenTelemetry の生成 AI の規約では CLIENT
AGENT_KINDS = frozenset({semconv.KIND_AGENT, semconv.KIND_CHAT})


# 今のスパン（グラフの外で動く処理が、子のスパンをつなぐ先。#376）。asyncio のタスクに引き継がれる
current_span: ContextVar["Span | None"] = ContextVar("graphloop_current_span", default=None)


@contextmanager
def span_in_context(span: "Span") -> Iterator["Span"]:
    """with の中では span を今のスパンにする（中で呼ぶ部品が、そこに子のスパンをつなぐ）。"""
    token = current_span.set(span)
    try:
        yield span
    finally:
        current_span.reset(token)


def trace_id_for(run_id: str) -> str:
    """実行 ID から決まる 32 桁のトレース ID（再開しても同じトレースになる）。"""
    return hashlib.sha256(run_id.encode()).hexdigest()[:32]


def nanoseconds(iso_time: str) -> int:
    """ISO 8601 の時刻を、OpenTelemetry の時刻（1970 年からのナノ秒）にする。"""
    return int(datetime.fromisoformat(iso_time).timestamp() * 1_000_000) * 1000


def otel_value(value: Any) -> Any:
    """OpenTelemetry の属性に入る形にする（文字列・数・真偽と、その並び。ほかは JSON の文字列）。"""
    if isinstance(value, str | bool | int | float):
        return value
    if isinstance(value, Sequence) and all(isinstance(item, str) for item in value):
        return list(value)
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def otel_attributes(attributes: dict[str, Any]) -> dict[str, Any]:
    converted = {key: otel_value(value) for key, value in attributes.items()}
    return {key: value for key, value in converted.items() if value is not None}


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
    # ほかのトレースのスパンへのリンク（仕事の単位のトレースと、それを呼んだ実行のノード。#348）
    links: list[dict[str, str]] = field(default_factory=list)
    end_time: str | None = None
    status: SpanStatus | None = None
    # 同じスパンの OpenTelemetry の側（SDK を組み立てていなければ、何もしないスパン）
    otel_span: trace.Span = field(default=trace.INVALID_SPAN, repr=False)

    @property
    def is_open(self) -> bool:
        return self.end_time is None

    def set_attributes(self, attributes: dict[str, Any]) -> None:
        self.attributes.update(attributes)
        self.otel_span.set_attributes(otel_attributes(attributes))
        self.tracer.refresh_live()

    def add_link(self, other: "Span") -> None:
        """ほかのトレースのスパンへのリンクを足す（開いているあいだだけ）。"""
        self.links.append({"trace_id": other.trace_id, "span_id": other.span_id})
        self.otel_span.add_link(other.otel_span.get_span_context())
        self.tracer.refresh_live()

    def add_event(self, name: str, attributes: dict[str, Any] | None = None) -> None:
        time = now_iso()
        self.events.append({"name": name, "time": time, "attributes": attributes or {}})
        self.otel_span.add_event(
            name, otel_attributes(attributes or {}), timestamp=nanoseconds(time)
        )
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
        self.end_otel_span(error_type)
        self.tracer.finish(self)

    def end_otel_span(self, error_type: str | None) -> None:
        if error_type is not None:
            self.otel_span.set_attribute(semconv.ERROR_TYPE, error_type)
        self.otel_span.set_attribute(semconv.STATUS, self.status or "ok")
        if self.status == "error":
            self.otel_span.set_status(Status(StatusCode.ERROR, error_type))
        elif self.status == "ok":
            self.otel_span.set_status(Status(StatusCode.OK))
        # 止めた（interrupted）・断った（denied）は失敗ではないので、状態は付けない（UNSET）
        self.otel_span.end(end_time=nanoseconds(self.end_time or now_iso()))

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
            "links": self.links,
        }


class Tracer:
    def __init__(
        self,
        run_dir: Path,
        run_id: str,
        otel_tracer: trace.Tracer | None = None,
        sink: SpanSink | None = None,
    ) -> None:
        self.run_dir = run_dir
        # 渡さなければ、entrypoints が組み立てた置き場（#504）
        self.sink = sink or span_sink_for(run_dir)
        self.trace_id = trace_id_for(run_id)
        self.open_spans: dict[str, Span] = {}
        self.lock = threading.Lock()
        # 渡さなければ、entrypoints が組み立てた全体の TracerProvider から取る
        self.otel_tracer = otel_tracer or trace.get_tracer(
            semconv.INSTRUMENTATION_NAME, schema_url=semconv.SCHEMA_URL
        )

    def start_span(
        self,
        name: str,
        kind: str,
        parent: Span | None = None,
        attributes: dict[str, Any] | None = None,
        start_time: str | None = None,
        new_trace: bool | str = False,
    ) -> Span:
        """スパンを開く。new_trace なら、新しいトレースの頭にし、parent とリンクで両方向に
        つなぐ（仕事の単位。#348）。文字列なら、それをトレース ID にする（再開のとき、
        同じトレースに続ける）。
        spans.jsonl では、今の画面が木を描けるよう、新しいトレースの頭にも parent を残す。
        OpenTelemetry の側は親のない根にする。"""
        span_id = secrets.token_hex(8)
        start_time = start_time or now_iso()
        attributes = {semconv.KIND: kind, **(attributes or {})}
        if new_trace:
            trace_id = new_trace if isinstance(new_trace, str) else secrets.token_hex(16)
        else:
            trace_id = parent.trace_id if parent else self.trace_id
        otel_links = (
            [trace.Link(parent.otel_span.get_span_context())] if new_trace and parent else None
        )
        if new_trace:
            # 新しいトレースは、今の文脈を引き継がない根にする（空の文脈を渡す）
            otel_context = trace.set_span_in_context(trace.INVALID_SPAN)
        else:
            otel_context = trace.set_span_in_context(parent.otel_span) if parent else None
        otel_span = self.otel_tracer.start_span(
            name,
            context=otel_context,
            links=otel_links,
            kind=trace.SpanKind.CLIENT if kind in AGENT_KINDS else trace.SpanKind.INTERNAL,
            attributes=otel_attributes(
                {
                    **attributes,
                    semconv.RECORD_TRACE_ID: trace_id,
                    semconv.RECORD_SPAN_ID: span_id,
                }
            ),
            start_time=nanoseconds(start_time),
        )
        span = Span(
            tracer=self,
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent.span_id if parent else None,
            name=name,
            start_time=start_time,
            attributes=attributes,
            otel_span=otel_span,
        )
        if new_trace and parent:
            span.links.append({"trace_id": parent.trace_id, "span_id": parent.span_id})
        with self.lock:
            self.open_spans[span.span_id] = span
        if new_trace and parent:
            parent.add_link(span)  # live.json も書き直す
        else:
            self.refresh_live()
        return span

    def finish(self, span: Span) -> None:
        with self.lock:
            self.open_spans.pop(span.span_id, None)
        self.sink.finished(span.to_record())
        self.refresh_live()

    def refresh_live(self) -> None:
        with self.lock:
            records = [span.to_record() for span in self.open_spans.values()]
        self.sink.open_spans_changed(records)

    def end_all_open(self, status: "SpanStatus" = "interrupted") -> None:
        """止めるとき、開いたままのスパンを子から順に閉じる。"""
        with self.lock:
            spans = list(self.open_spans.values())
        for span in reversed(spans):
            span.end(status)
