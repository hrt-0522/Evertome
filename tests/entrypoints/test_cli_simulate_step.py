"""作り物のセッションの 1 歩の待ち時間（textbook loop --simulate-step の既定。#406）。"""

from textbook_creator.entrypoints.cli import (
    DEFAULT_SIMULATE_STEP_SECONDS,
    SIMULATE_STEP_ENV,
    default_simulate_step,
)


def test_without_the_environment_variable_the_step_stays_as_on_the_screen(monkeypatch):
    monkeypatch.delenv(SIMULATE_STEP_ENV, raising=False)
    assert default_simulate_step() == DEFAULT_SIMULATE_STEP_SECONDS == 0.4


def test_the_environment_variable_sets_the_step(monkeypatch):
    monkeypatch.setenv(SIMULATE_STEP_ENV, "0.02")
    assert default_simulate_step() == 0.02


def test_tests_run_the_loop_process_with_a_short_step():
    """テストが起こすループのプロセスは、画面向けの 0.4 秒を待たない（tests/conftest.py）。"""
    assert default_simulate_step() < DEFAULT_SIMULATE_STEP_SECONDS
