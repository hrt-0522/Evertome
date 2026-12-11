"""手順の段ごとにかかった秒数を測る（#312）。

    timer = StepTimer()
    with timer.step("ページと CSS の組み直し"):
        ...
    logger.info("公開：%s", timer.summary())

段の途中で例外が出ても、そこまでの秒数は残る（失敗した公開でも、どこで時間を使ったか分かる）。

段は OpenTelemetry の CI/CD の規約の「パイプラインのタスク」のスパンにもなる（#320。
docs/design/delivery.md の「観測へのつなぎ」）。今のスパン（パイプラインの 1 回）の子になる。
使うのは OpenTelemetry の API だけ（SDK を組み立てていなければ何もしない）。
"""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

# OpenTelemetry の CI/CD の規約の名前（規約は「リリース候補」で変わりうるので、ここだけに書く）
TASK_NAME = "cicd.pipeline.task.name"
TASK_RESULT = "cicd.pipeline.task.run.result"
RESULT_SUCCESS = "success"
RESULT_FAILURE = "failure"
INSTRUMENTATION_NAME = "textbook_creator.steps"


@dataclass(frozen=True)
class StepTime:
    name: str
    seconds: float


class StepTimer:
    def __init__(
        self, clock: Callable[[], float] = time.monotonic, tracer: trace.Tracer | None = None
    ) -> None:
        self.clock = clock
        self.started = clock()
        self.steps: list[StepTime] = []
        self.tracer = tracer or trace.get_tracer(INSTRUMENTATION_NAME)

    @contextmanager
    def step(self, name: str) -> Iterator[None]:
        start = self.clock()
        with self.tracer.start_as_current_span(
            name,
            attributes={TASK_NAME: name},
            record_exception=True,
            set_status_on_exception=True,
        ) as span:
            try:
                yield
            except BaseException:
                span.set_attribute(TASK_RESULT, RESULT_FAILURE)
                raise
            else:
                span.set_attribute(TASK_RESULT, RESULT_SUCCESS)
                span.set_status(Status(StatusCode.OK))
            finally:
                self.steps.append(StepTime(name, self.clock() - start))

    def total_seconds(self) -> float:
        return self.clock() - self.started

    def summary(self) -> str:
        """「全体 300.0 秒（ページ 3.1 秒・push 108.0 秒）」の形にする。"""
        parts = "・".join(f"{step.name} {step.seconds:.1f} 秒" for step in self.steps)
        return f"全体 {self.total_seconds():.1f} 秒（{parts}）"
