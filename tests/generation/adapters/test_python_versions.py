"""掲載コードを、この計算機に入っている Python で直接動かす台（ADR 0131）。"""

import platform
import sys
from pathlib import Path

import pytest

from evertome.generation.adapters.rendering import python_versions
from evertome.generation.adapters.rendering.python_versions import run_versions
from evertome.generation.application.site import lab_policy

POLICY = Path(lab_policy.__file__).read_text(encoding="utf-8")
HERE = platform.python_version()
MINOR = ".".join(HERE.split(".")[:2])


@pytest.fixture(autouse=True)
def only_this_python(monkeypatch):
    monkeypatch.setattr(python_versions, "candidates", lambda wanted: [sys.executable])


def run(source, mock=""):
    [record] = run_versions([MINOR], POLICY, [dict(file="a.py", source=source, mock=mock)])
    assert record["actual"] == HERE
    [result] = record["runs"]
    return result


def test_lessons_run_on_the_real_interpreter():
    result = run(
        "from collections import deque\nimport heapq as h\n"
        "class Node:\n    def __init__(self, value):\n        self.value = value\n"
        "queue = deque([1, 2])\nheap = [3, 1]\nh.heapify(heap)\n"
        "print('値', queue.popleft(), h.heappop(heap), Node(5).value)\n"
    )
    assert result == dict(file="a.py", stdout="値 1 1 5\n", error="")
    assert run("print(mock_api('x'))", "返事")["stdout"] == "返事\n"


def test_failures_are_reported_not_raised():
    assert "ZeroDivisionError" in run("print(1 // 0)")["error"]
    assert "文字を超えました" in run("print('a' * 40000)")["error"]


@pytest.mark.parametrize(
    "source",
    ["import os", "open('x', 'w')", "f = open\nprint(f)", "print(().__class__)", "x = __import__"],
)
def test_lessons_cannot_reach_files_or_the_system(source):
    assert run(source)["error"]


def test_endless_lessons_are_stopped(monkeypatch):
    monkeypatch.setattr(python_versions, "TIMEOUT", 2)
    assert run("while True:\n    pass")["error"]


def test_versions_not_installed_are_left_unrun():
    assert run_versions(["3.99"], POLICY, [dict(file="a.py", source="print(1)")]) == [
        dict(wanted="3.99", actual="", runs=[])
    ]
    assert python_versions.matches("3.12", "3.12.7")
    assert not python_versions.matches("3.1", "3.12.7")
    assert not python_versions.matches("3.15.3", "3.15.1")
