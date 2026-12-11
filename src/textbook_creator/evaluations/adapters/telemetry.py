"""採点の結果を、OpenTelemetry の出来事（約束 3）として出す。

採点 1 回（章 1 つ）を「evaluate <章>」のスパンにし、項目ごとの記録をその出来事にする。使うのは
OpenTelemetry の API だけ（SDK と送り先は entrypoints/telemetry.py）。
"""

from opentelemetry import trace

from textbook_creator.contracts.evaluation import CHAPTER_ID, EVENT_NAME, EvaluationResult

INSTRUMENTATION_NAME = "textbook_creator.evaluations"


class OpenTelemetrySink:
    def __init__(self, tracer: trace.Tracer | None = None) -> None:
        self.tracer = tracer or trace.get_tracer(INSTRUMENTATION_NAME)

    def emit(self, results: list[EvaluationResult]) -> None:
        if not results:
            return
        chapter_id = results[0].subject.chapter_id
        with self.tracer.start_as_current_span(
            f"evaluate {chapter_id}", attributes={CHAPTER_ID: chapter_id}
        ) as span:
            for result in results:
                span.add_event(EVENT_NAME, result.to_attributes())
