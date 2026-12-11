"""手順の段ごとにかかった秒数を測る（#312）。

    timer = StepTimer()
    with timer.step("ページと CSS の組み直し"):
        ...
    logger.info("公開：%s", timer.summary())

段の途中で例外が出ても、そこまでの秒数は残る（失敗した公開でも、どこで時間を使ったか分かる）。
"""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass


@dataclass(frozen=True)
class StepTime:
    name: str
    seconds: float


class StepTimer:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self.started = clock()
        self.steps: list[StepTime] = []

    @contextmanager
    def step(self, name: str) -> Iterator[None]:
        start = self.clock()
        try:
            yield
        finally:
            self.steps.append(StepTime(name, self.clock() - start))

    def total_seconds(self) -> float:
        return self.clock() - self.started

    def summary(self) -> str:
        """「全体 300.0 秒（ページ 3.1 秒・push 108.0 秒）」の形にする。"""
        parts = "・".join(f"{step.name} {step.seconds:.1f} 秒" for step in self.steps)
        return f"全体 {self.total_seconds():.1f} 秒（{parts}）"
