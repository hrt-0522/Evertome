import json
import time

from textbook_creator.adapters.storage.library import Library
from textbook_creator.entrypoints.bootstrap import open_book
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
    supervisor = Supervisor(library, open_book, clock=lambda: 10_000.0)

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
    supervisor = Supervisor(library, open_book)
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
    supervisor = Supervisor(library, open_book, clock=lambda: 10_000.0)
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
    supervisor = Supervisor(library, open_book, clock=lambda: 10_000.0)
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

    # 全章を書き終えたら、次の Start は仕上げ（ライフサイクル）
    assert supervisor.status(book).next_graph == "finish"
    # 終わった実行のあとに実行を Start すると、続きではなく新しい実行を始める
    second = supervisor.status(book).latest_run
    supervisor.start(book, graph="write")
    wait_while(lambda: supervisor.status(book).latest_run["run_id"] == second["run_id"])


def finished_book(tmp_path):
    """設計書と原稿があり、全章を書き終えた本（修正の自動起動の判断を試す）。"""
    from book_fixtures import REQUIREMENTS, write_two_chapter_book

    from textbook_creator.adapters.storage.progress import WriteStore
    from textbook_creator.domain.book import ChapterProgress, Progress

    library = Library(tmp_path / "books")
    book = library.create("本", simulate=True)
    book.intake_store().commit(REQUIREMENTS)
    write_two_chapter_book(book.root)
    WriteStore(book.paths).save_progress(
        Progress(
            design_version="v001",
            chapters=[
                ChapterProgress(
                    id=chapter_id, title="", part_id="p1", plan_digest="", status="passed"
                )
                for chapter_id in ("ch01", "ch02")
            ],
        )
    )
    from textbook_creator.common.files import write_json_atomic

    write_json_atomic(book.paths.finish_state_path, {"status": "completed"})
    return library, book


def fake_run(book, run_id: str, status: str, started_at: str) -> None:
    run_dir = book.paths.runs_dir / run_id
    run_dir.mkdir(parents=True)
    record = {"run_id": run_id, "graph": "revise", "status": status, "started_at": started_at}
    (run_dir / "run.json").write_text(json.dumps(record), encoding="utf-8")


def test_revisions_waiting_decides_when_to_start_the_revise_loop(tmp_path):

    library, book = finished_book(tmp_path)
    supervisor = Supervisor(library, open_book, clock=lambda: 10_000.0)
    idle = {"desired": "idle"}
    assert not supervisor.revisions_waiting(book, idle)  # 採用した項目がない
    book.paths.finish_state_path.unlink()
    open_book(book.paths.root).revisions.add("human", ["ch01"], "完成の前に足した項目")
    assert not supervisor.revisions_waiting(book, idle)  # 完成にする前は直さない（ライフサイクル）
    book.paths.finish_state_path.write_text('{"status": "completed"}', encoding="utf-8")
    store = open_book(book.paths.root).revisions
    store.set_status("r0001", "declined")

    candidate = store.add("feedback", ["ch01"], "読者の指摘", quoted=True)
    assert supervisor.revisions_waiting(book, idle)  # 振り分け役がまだ見ていない候補がある
    store.apply_judgment(candidate.id, "ask", "", "どうしますか", "著者が決める")
    assert not supervisor.revisions_waiting(book, idle)  # 人に聞くことにした候補だけでは始めない
    store.set_status(candidate.id, "accepted")
    assert supervisor.revisions_waiting(book, idle)
    assert not supervisor.revisions_waiting(book, {"desired": "stopped"})

    meta = json.loads(book.paths.meta_path.read_text(encoding="utf-8"))
    book.paths.meta_path.write_text(json.dumps({**meta, "auto_revise": False}), encoding="utf-8")
    assert not supervisor.revisions_waiting(book, idle)  # 自動で直さない本
    book.paths.meta_path.write_text(json.dumps(meta), encoding="utf-8")

    # 前の修正の実行が失敗していたら、そのあとに採用された項目があるときだけ始める
    fake_run(book, "20000101-000000-revise", "failed", "2000-01-01T00:00:00+00:00")
    assert supervisor.revisions_waiting(book, idle)  # 失敗のあとに採用した項目がある
    fake_run(book, "29990101-000000-revise", "failed", "2999-01-01T00:00:00+00:00")
    assert not supervisor.revisions_waiting(book, idle)  # 失敗より前の項目しかない
    fake_run(book, "29990102-000000-revise", "stopped", "2999-01-02T00:00:00+00:00")
    assert not supervisor.revisions_waiting(book, idle)  # 止めた実行は、人の Start に任せる


def test_the_loop_command_accepts_every_graph_the_supervisor_starts(tmp_path):
    """見回りが起こすコマンドの --graph は、どのフェーズのグラフも受け付ける（修正を含む）。"""
    from textbook_creator.application.app import PHASE_LABELS
    from textbook_creator.entrypoints.cli import main

    library, book = finished_book(tmp_path)
    for graph in PHASE_LABELS:
        command = loop_command(book, "check", graph)
        assert main(command[command.index("loop") :]) == 0
