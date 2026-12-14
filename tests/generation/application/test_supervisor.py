"""見回り（Supervisor）を、本物のループのプロセス（adapters/process）と組み合わせて試す。

判断だけを試すテストは test_supervisor_decisions.py（プロセスを起こさない作り物の口を使う）。
"""

import json
import time

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.process.launcher import ProcessLauncher, loop_command
from evertome.generation.adapters.storage.library import Library
from evertome.generation.application.supervisor import Supervisor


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
    open_book(book.root).intake.commit(REQUIREMENTS)
    return library, book


# 止める・起こし直すテストは計画の途中で止めるので、1 歩に少し間を置く
# （tests/conftest.py は 0 秒。#406）
STEP_TO_STOP_IN_THE_MIDDLE = "0.1"


def test_stop_then_start_resumes_and_goes_idle_when_done(tmp_path, monkeypatch):
    monkeypatch.setenv("EVERTOME_SIMULATE_STEP_SECONDS", STEP_TO_STOP_IN_THE_MIDDLE)
    library, book = committed_book(tmp_path)
    supervisor = Supervisor(library, ProcessLauncher(), open_book, clock=lambda: 10_000.0)

    assert supervisor.start(book).alive  # 実行がないので run
    wait_while(lambda: not list(book.paths.runs_dir.glob("*/run.json")))
    supervisor.stop(book)
    wait_while(lambda: supervisor.status(book).alive)
    assert supervisor.status(book).latest_run["status"] in ("stopped", "completed")

    supervisor.start(book)  # 続きから（daemon）
    wait_while(lambda: supervisor.status(book).alive)
    plan = supervisor.status(book).latest_run
    assert plan["status"] == "completed"
    assert plan["outcome_label"] == "設計書ができた"

    # 計画が終わったら、Start を待たずに実行を始める（修正のフェーズまで止めない。#41）
    status = supervisor.tick_book(book)
    assert status.desired == "running"
    assert status.graph == "write"
    assert status.message == "計画が終わったので、実行を始めました"
    # 画面が言語ごとに言い直すための code と値（フェーズはグラフの ID。#466）
    assert status.message_code == "phase_continues"
    assert status.message_values == {"phase": "plan", "following": "write"}
    supervisor.stop(book)
    wait_while(lambda: supervisor.status(book).alive)


def test_one_start_runs_plan_write_and_finish_then_enters_the_revise_phase(tmp_path):
    """要件書を作ったあと、1 回の Start で計画・実行・仕上げまで続けて動き、人に返さない。"""
    library, book = committed_book(tmp_path)
    supervisor = Supervisor(library, ProcessLauncher(), open_book, clock=lambda: 10_000.0)
    supervisor.start(book)
    wait_while(lambda: supervisor.tick_book(book).desired != "idle", timeout=240)

    status = supervisor.status(book)
    graphs = [
        json.loads(path.read_text())["graph"]
        for path in sorted(book.paths.runs_dir.glob("*/run.json"))
    ]
    assert sorted(graphs) == ["finish", "plan", "write"]
    assert status.latest_run["status"] == "completed"
    assert status.message == "仕上げが終わりました"
    assert (status.message_code, status.message_values) == ("phase_finished", {"phase": "finish"})
    services = open_book(book.root)
    assert services.finish.completed()  # 「完成にする」を押さなくても、修正のフェーズに入る
    assert status.next_graph == "revise"


def test_outdated_code_is_detected_from_when_the_loop_started(tmp_path):
    import os

    library, book = committed_book(tmp_path)
    supervisor = Supervisor(library, ProcessLauncher(), open_book)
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


def test_restart_stops_at_a_node_boundary_and_resumes(tmp_path, monkeypatch):
    monkeypatch.setenv("EVERTOME_SIMULATE_STEP_SECONDS", STEP_TO_STOP_IN_THE_MIDDLE)
    library, book = committed_book(tmp_path)
    supervisor = Supervisor(library, ProcessLauncher(), open_book, clock=lambda: 10_000.0)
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
    assert supervisor.status(book).latest_run["status"] == "completed"  # 見回らずに見る
    assert "daemon plan" in (book.paths.runs_dir / "loop.log").read_text(encoding="utf-8")


def test_start_after_a_finished_run_and_placed_assets_start_a_new_write_run(tmp_path):
    from book_fixtures import require_icons

    library, book = committed_book(tmp_path)
    supervisor = Supervisor(library, ProcessLauncher(), open_book, clock=lambda: 10_000.0)
    supervisor.start(book)  # 計画
    wait_while(lambda: not list(book.paths.runs_dir.glob("*/run.json")))
    wait_while(lambda: supervisor.status(book).alive)  # 見回らずに待つ（実行はまだ始まらない）
    require_icons(book.paths, ["ch02"])

    # 次の見回りで、実行を続けて始める：ch02 は素材待ちで後回し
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

    # 後回しにした章を書き終えたら、続けて仕上げる（修正のフェーズまで止めない）
    assert supervisor.load_state(book)["graph"] == "finish"
    assert supervisor.status(book).latest_run["graph"] == "finish"
    assert open_book(book.root).finish.completed()


def finished_book(tmp_path):
    """設計書と原稿があり、全章を書き終えた本（修正の自動起動の判断を試す）。"""
    from book_fixtures import REQUIREMENTS, write_two_chapter_book

    from evertome.generation.adapters.storage.progress import ProgressStore
    from evertome.generation.domain.book import ChapterProgress, Progress

    library = Library(tmp_path / "books")
    book = library.create("本", simulate=True)
    open_book(book.root).intake.commit(REQUIREMENTS)
    write_two_chapter_book(book.root)
    ProgressStore(book.paths).save_progress(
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
    from evertome.common.files import write_json_atomic

    write_json_atomic(book.paths.finish_state_path, {"status": "completed"})
    return library, book


def fake_run(book, run_id: str, status: str, started_at: str) -> None:
    run_dir = book.paths.runs_dir / run_id
    run_dir.mkdir(parents=True)
    record = {"run_id": run_id, "graph": "revise", "status": status, "started_at": started_at}
    (run_dir / "run.json").write_text(json.dumps(record), encoding="utf-8")


def test_revisions_waiting_decides_when_to_start_the_revise_loop(tmp_path):

    library, book = finished_book(tmp_path)
    supervisor = Supervisor(library, ProcessLauncher(), open_book, clock=lambda: 10_000.0)
    idle = {"desired": "idle"}
    assert not supervisor.revisions_waiting(book, idle)  # 採用した項目がない
    book.paths.finish_state_path.unlink()
    open_book(book.paths.root).revisions.add("human", ["ch01"], "仕上げの前に足した項目")
    assert not supervisor.revisions_waiting(book, idle)  # 仕上げる前は直さない（ライフサイクル）
    book.paths.finish_state_path.write_text('{"status": "completed"}', encoding="utf-8")
    store = open_book(book.paths.root).revisions
    store.set_status("r0001", "declined")

    candidate = store.add("feedback", ["ch01"], "読者の指摘", quoted=True)
    assert supervisor.revisions_waiting(book, idle)  # 振り分け役がまだ見ていない候補がある
    store.apply_judgment(candidate.id, "fix", "", "直せる")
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
    from evertome.entrypoints.cli import main
    from evertome.generation.application.app import PHASE_LABELS

    library, book = finished_book(tmp_path)
    for graph in PHASE_LABELS:
        command = loop_command(book, "check", graph)
        assert main(command[command.index("loop") :]) == 0


def test_chapters_set_aside_are_picked_up_by_the_patrol(tmp_path):
    """要確認で止まった章は、見回りが「章を書き直す」項目にして修正のループを起こす（#265）。"""
    from evertome.generation.adapters.storage.progress import ProgressStore

    library, book = finished_book(tmp_path)
    supervisor = Supervisor(library, ProcessLauncher(), open_book, clock=lambda: 10_000.0)
    idle = {"desired": "idle"}
    assert not supervisor.revisions_waiting(book, idle)  # 要確認の章もない
    store = ProgressStore(book.paths)
    progress = store.progress()
    assert progress is not None
    progress.chapters[0].status = "needs_human"
    store.save_progress(progress)

    assert supervisor.revisions_waiting(book, idle)
    items = open_book(book.paths.root).revisions.items()
    assert [(item.pages, item.kind, item.status) for item in items] == [
        (["ch01"], "rewrite", "accepted")
    ]
    open_book(book.paths.root).revisions.set_status(items[0].id, "declined")
    assert not supervisor.revisions_waiting(book, idle)  # 1 章 1 回。見送ったら足し直さない


def test_a_run_recorded_before_wait_values_existed_fits_the_api(tmp_path):
    """#471 より前の run.json には wait_values がない。状態の API の形に合わせる（#481）。"""
    from evertome.entrypoints.api.schemas.books import LatestRun

    library, book = finished_book(tmp_path)
    run_dir = book.paths.runs_dir / "20261201-000000-revise-0001"
    run_dir.mkdir(parents=True)
    record = {
        "run_id": "20261201-000000-revise-0001",
        "graph": "revise",
        "status": "completed",
        "started_at": "2026-12-01T00:00:00+00:00",
        "updated_at": "2026-12-01T00:10:00+00:00",
        "wait_until": None,
        "wait_reason": None,
    }
    (run_dir / "run.json").write_text(json.dumps(record), encoding="utf-8")
    supervisor = Supervisor(library, ProcessLauncher(), open_book, clock=lambda: 10_000.0)

    latest = supervisor.status(book).to_json()["latest_run"]

    assert latest["wait_values"] == {}
    LatestRun.model_validate(latest)
