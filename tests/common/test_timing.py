"""段ごとの秒数を測る道具（common/timing.py。#312）。"""

import pytest

from textbook_creator.common.timing import StepTime, StepTimer


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def test_each_step_and_the_whole_are_measured():
    clock = FakeClock()
    timer = StepTimer(clock=clock)
    with timer.step("ページ"):
        clock.now += 3.0
    clock.now += 1.0  # 段の外で使った時間は、全体にだけ入る
    with timer.step("push"):
        clock.now += 108.25
    assert timer.steps == [StepTime("ページ", 3.0), StepTime("push", 108.25)]
    assert timer.summary() == "全体 112.2 秒（ページ 3.0 秒・push 108.2 秒）"


def test_a_step_that_fails_is_still_recorded():
    clock = FakeClock()
    timer = StepTimer(clock=clock)
    with pytest.raises(RuntimeError), timer.step("push"):
        clock.now += 5.0
        raise RuntimeError("push が失敗した")
    assert timer.steps == [StepTime("push", 5.0)]
