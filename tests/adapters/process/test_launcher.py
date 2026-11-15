"""ループのプロセスを起こす口（adapters/process/launcher.py）。"""

import os
import sys
import time
from pathlib import Path

import pytest

import textbook_creator
from textbook_creator.adapters.process import launcher as launcher_module
from textbook_creator.adapters.process.launcher import (
    PACKAGE_DIR,
    ProcessLauncher,
    loop_command,
    newest_code_time,
)
from textbook_creator.adapters.storage.library import Library
from textbook_creator.domain.book import Book


def wait_until(predicate, timeout=30.0) -> None:
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            raise AssertionError("時間内に終わりませんでした")
        time.sleep(0.02)


@pytest.fixture
def no_caffeinate(monkeypatch, tmp_path):
    monkeypatch.setattr(launcher_module, "CAFFEINATE", tmp_path / "no-caffeinate")


def test_loop_command_runs_the_same_package_for_one_book(tmp_path, no_caffeinate):
    book = Library(tmp_path / "books").create("本", simulate=True)
    command = loop_command(book, "daemon", "write")
    assert command == [
        sys.executable,
        "-m",
        "textbook_creator",
        "loop",
        "--book",
        str(book.root),
        "daemon",
        "--graph",
        "write",
        "--simulate",
    ]


def test_loop_command_keeps_a_real_book_real_and_adds_caffeinate_when_present(
    tmp_path, monkeypatch
):
    book = Library(tmp_path / "books").create("本")
    caffeinate = tmp_path / "caffeinate"
    caffeinate.touch()
    monkeypatch.setattr(launcher_module, "CAFFEINATE", caffeinate)
    command = loop_command(book, "run", "plan")
    assert command[:3] == [str(caffeinate), "-is", sys.executable]
    assert "--simulate" not in command


def test_package_dir_is_the_textbook_creator_package():
    assert PACKAGE_DIR == Path(textbook_creator.__file__).resolve().parent


def test_newest_code_time_skips_the_screen_files_and_caches(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher_module, "PACKAGE_DIR", tmp_path)
    times = {"module.py": 1_000.0, "static/app.js": 3_000.0, "__pycache__/module.pyc": 4_000.0}
    for name, modified in times.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")
        os.utime(path, (modified, modified))
    assert newest_code_time() == 1_000.0
    assert ProcessLauncher().newest_code_time() == 1_000.0


def waiting_book(tmp_path, monkeypatch) -> tuple[Book, Path]:
    """起こすと、合図のファイルが置かれるまで待ってから作業の場所を書いて終わるループ（の代わり）。"""
    book = Library(tmp_path / "books").create("本", simulate=True)
    signal = tmp_path / "signal"
    script = (
        "import os, pathlib, sys, time\n"
        "signal = pathlib.Path(sys.argv[1])\n"
        "while not signal.exists():\n"
        "    time.sleep(0.01)\n"
        "print('cwd=' + os.getcwd())\n"
    )
    monkeypatch.setattr(
        launcher_module,
        "loop_command",
        lambda book, subcommand, graph: [sys.executable, "-c", script, str(signal)],
    )
    return book, signal


def test_spawn_runs_in_the_book_in_its_own_session_and_logs(tmp_path, monkeypatch):
    book, signal = waiting_book(tmp_path, monkeypatch)
    launcher = ProcessLauncher()
    pid = launcher.spawn(book, "run", "plan")
    try:
        assert launcher.child_pid(book) == pid
        assert launcher.alive(pid)
        assert os.getsid(pid) != os.getsid(0)  # サーバーが落ちても道連れにならない
    finally:
        signal.touch()
    wait_until(lambda: launcher.child_pid(book) is None)
    assert book.id not in launcher.processes  # 終わったプロセスは忘れる
    log = (book.paths.runs_dir / "loop.log").read_text(encoding="utf-8")
    assert " run plan =====" in log
    assert f"cwd={book.root}" in log


def test_spawn_appends_to_the_log(tmp_path, monkeypatch):
    book, signal = waiting_book(tmp_path, monkeypatch)
    signal.touch()
    launcher = ProcessLauncher()
    for subcommand in ("run", "daemon"):
        launcher.spawn(book, subcommand, "write")
        wait_until(lambda: launcher.child_pid(book) is None)
    log = (book.paths.runs_dir / "loop.log").read_text(encoding="utf-8")
    assert log.index(" run write =====") < log.index(" daemon write =====")


def test_child_pid_is_none_for_a_book_it_did_not_start(tmp_path):
    book = Library(tmp_path / "books").create("本")
    assert ProcessLauncher().child_pid(book) is None
