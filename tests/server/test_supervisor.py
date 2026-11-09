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


def test_outdated_code_is_detected_from_when_the_loop_started(tmp_path):
    import os

    library, book = committed_book(tmp_path)
    supervisor = Supervisor(library)
    lock = book.paths.runs_dir / "LOCK"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(str(os.getpid()))  # 動いているループのふり（このテストのプロセス）
    os.utime(lock, (946684800, 946684800))  # 2000 年に動き始めた＝コードのほうが新しい
    assert supervisor.status(book).code_outdated
    future = time.time() + 3600
    os.utime(lock, (future, future))
    assert not supervisor.status(book).code_outdated
    lock.unlink()
    assert not supervisor.status(book).code_outdated  # 動いていなければ出さない


def test_restart_stops_at_a_node_boundary_and_resumes(tmp_path):
    library, book = committed_book(tmp_path)
    supervisor = Supervisor(library, clock=lambda: 10_000.0)
    supervisor.start(book)
    wait_while(lambda: not list(book.paths.runs_dir.glob("*/run.json")))
    first_pid = supervisor.status(book).pid

    status = supervisor.restart(book)
    assert status.restarting and book.paths.stop_file.exists()
    wait_while(lambda: supervisor.live_pid(book) == first_pid)
    status = supervisor.tick_book(book)  # 止まったので、続きから起こし直す
    assert status.alive and status.pid != first_pid and not status.restarting
    assert supervisor.load_state(book)["message"] == "新しいコードで続きから動かしました"
    wait_while(lambda: supervisor.status(book).alive)
    status = supervisor.tick_book(book)
    assert status.latest_run["status"] == "completed"
    assert "daemon plan" in (book.paths.runs_dir / "loop.log").read_text(encoding="utf-8")


def test_start_after_a_finished_run_and_placed_assets_start_a_new_write_run(tmp_path):
    from book_fixtures import require_icons

    library, book = committed_book(tmp_path)
    supervisor = Supervisor(library, clock=lambda: 10_000.0)
    supervisor.start(book)  # 計画
    wait_while(lambda: not supervisor.tick_book(book).desired == "idle")
    require_icons(book.paths, ["ch02"])

    supervisor.start(book)  # 実行：ch02 は素材待ちで後回し
    wait_while(lambda: not supervisor.tick_book(book).desired == "idle")
    first = supervisor.status(book).latest_run
    assert (first["status"], first["outcome"]) == ("completed", "set_aside")

    supervisor.tick_book(book)  # 素材がまだないので、何もしない
    assert not supervisor.status(book).alive

    icon = book.paths.assets_dir / "aws-icons" / "Arch_AWS-Lambda_48.svg"
    icon.parent.mkdir(parents=True)
    icon.write_text("<svg/>", encoding="utf-8")
    status = supervisor.tick_book(book)  # 置かれたので、新しい実行で後回しにした章を書く
    assert status.alive and status.desired == "running"
    assert "後回しにした章" in supervisor.load_state(book)["message"]
    wait_while(lambda: not supervisor.tick_book(book).desired == "idle")
    assert supervisor.status(book).latest_run["run_id"] != first["run_id"]

    # 終わった実行のあとの Start は、続きではなく新しい実行を始める
    supervisor.start(book)
    assert supervisor.status(book).latest_run["run_id"] != first["run_id"]
