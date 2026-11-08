import json
import time

from textbook_creator.book.library import Library
from textbook_creator.server.supervisor import Supervisor, loop_command


def wait_while(predicate, timeout=90.0):
    deadline = time.monotonic() + timeout
    while predicate():
        if time.monotonic() > deadline:
            raise AssertionError("時間内に終わりませんでした")
        time.sleep(0.2)


def committed_book(tmp_path):
    from book_fixtures import REQUIREMENTS

    library = Library(tmp_path / "books")
    book = library.create("本", simulate=True)
    book.intake_store().commit(REQUIREMENTS)
    return library, book


def test_loop_command_runs_the_same_package_for_one_book(tmp_path):
    _, book = committed_book(tmp_path)
    command = loop_command(book, "daemon", "write")
    assert command[-7:] == [
        "loop",
        "--book",
        str(book.root),
        "daemon",
        "--graph",
        "write",
        "--simulate",
    ]
    assert "textbook_creator" in command


def test_stop_then_start_resumes_and_goes_idle_when_done(tmp_path):
    library, book = committed_book(tmp_path)
    supervisor = Supervisor(library, clock=lambda: 10_000.0)

    assert supervisor.start(book).alive  # 実行がないので run
    wait_while(lambda: not list(book.paths.runs_dir.glob("*/run.json")))
    supervisor.stop(book)
    wait_while(lambda: supervisor.status(book).alive)
    assert supervisor.status(book).latest_run["status"] in ("stopped", "completed")

    supervisor.start(book)  # 続きから（daemon）
    wait_while(lambda: supervisor.status(book).alive)
    status = supervisor.tick_book(book)
    assert status.latest_run["status"] == "completed"
    assert status.latest_run["outcome_label"] == "設計書ができた"
    assert status.desired == "idle"
    assert status.message == "計画が終わりました"

    # 計画が終わっても、実行は次の Start まで始めない
    assert (status.graph, status.next_graph) == ("plan", "write")
    supervisor.tick_book(book)
    assert not supervisor.status(book).alive
    graphs = {
        json.loads(path.read_text())["graph"] for path in book.paths.runs_dir.glob("*/run.json")
    }
    assert graphs == {"plan"}
