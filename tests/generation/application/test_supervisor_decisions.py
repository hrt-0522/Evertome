"""見回り（Supervisor）の判断を、プロセスを起こさない作り物の口（LoopLauncher）で試す。

いつ run（新しい実行）・daemon（続き）を起こすか、いつ何もしないか、画面に出す状態を確かめる。
本物のプロセスと組み合わせたテストは test_supervisor.py。
"""

import asyncio
import json
import os
import time

import pytest
from book_fixtures import REQUIREMENTS

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.library import Library
from evertome.generation.application.supervisor import (
    RESPAWN_SECONDS,
    BookBusyError,
    BookMissingError,
    Supervisor,
)
from evertome.generation.domain.book import Book
from evertome.generation.domain.ports import LoopLauncher


class FakeLauncher:
    """起こしたことだけを覚える口。プロセスの終わりはテストが finish で決める。"""

    def __init__(self) -> None:
        self.spawned: list[tuple[str, str, str]] = []
        self.running: dict[str, int] = {}
        self.alive_pids: set[int] = set()
        self.code_time = 0.0
        self.last_pid = 1000

    def spawn(self, book: Book, subcommand: str, graph: str) -> int:
        self.last_pid += 1
        self.spawned.append((book.id, subcommand, graph))
        self.running[book.id] = self.last_pid
        return self.last_pid

    def child_pid(self, book: Book) -> int | None:
        return self.running.get(book.id)

    def alive(self, pid: int) -> bool:
        return pid in self.alive_pids

    def newest_code_time(self) -> float:
        return self.code_time

    def finish(self, book: Book) -> None:
        self.running.pop(book.id, None)


class MovableClock:
    def __init__(self, now: float = 10_000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def book(tmp_path) -> Book:
    library = Library(tmp_path / "books")
    created = library.create("本", simulate=True)
    open_book(created.root).intake.commit(REQUIREMENTS)  # 次に始まるのは計画
    return created


@pytest.fixture
def launcher() -> FakeLauncher:
    return FakeLauncher()


@pytest.fixture
def clock() -> MovableClock:
    return MovableClock()


@pytest.fixture
def supervisor(book, launcher, clock) -> Supervisor:
    return Supervisor(Library(book.root.parent), launcher, open_book, clock=clock)


def write_run(book: Book, run_id: str, graph: str, status: str) -> None:
    run_dir = book.paths.runs_dir / run_id
    run_dir.mkdir(parents=True)
    record = {
        "run_id": run_id,
        "graph": graph,
        "status": status,
        "started_at": "2000-01-01T00:00:00+00:00",
    }
    (run_dir / "run.json").write_text(json.dumps(record), encoding="utf-8")


def test_the_fake_launcher_keeps_the_port(launcher):
    assert isinstance(launcher, LoopLauncher)


def test_start_without_a_run_spawns_a_new_run_of_the_next_graph(supervisor, launcher, book):
    status = supervisor.start(book)
    assert launcher.spawned == [(book.id, "run", "plan")]
    assert status.alive and status.pid == launcher.last_pid
    assert (status.desired, status.graph, status.message) == (
        "running",
        "plan",
        "新しい実行を始めました",
    )
    state = supervisor.load_state(book)
    assert (state["pid"], state["last_spawn"], state["fresh"]) == (
        launcher.last_pid,
        10_000.0,
        False,
    )


def test_a_stopped_run_is_resumed_only_after_the_respawn_interval(
    supervisor, launcher, book, clock
):
    supervisor.start(book)
    launcher.finish(book)
    write_run(book, "r1", "plan", "stopped")

    supervisor.tick_book(book)  # 起こした直後に落ちた：すぐには起こし直さない
    assert len(launcher.spawned) == 1
    clock.now += RESPAWN_SECONDS
    status = supervisor.tick_book(book)
    assert launcher.spawned[-1] == (book.id, "daemon", "plan")
    assert status.message == "続きから動かしました"


def test_start_on_a_stopped_run_resumes_it_at_once(supervisor, launcher, book):
    write_run(book, "r1", "plan", "stopped")
    supervisor.start(book)  # Start は last_spawn を 0 に戻すので、待たずに続きから
    assert launcher.spawned == [(book.id, "daemon", "plan")]


def test_start_after_a_completed_run_begins_a_new_run(supervisor, launcher, book):
    write_run(book, "r1", "plan", "completed")
    supervisor.start(book, graph="plan")
    assert launcher.spawned == [(book.id, "run", "plan")]


def test_a_finished_or_failed_run_makes_the_book_idle(supervisor, launcher, book):
    supervisor.start(book)
    launcher.finish(book)
    write_run(book, "r1", "plan", "failed")
    status = supervisor.tick_book(book)
    assert (status.desired, status.message) == ("idle", "計画が失敗しました")
    assert len(launcher.spawned) == 1
    supervisor.tick_book(book)  # idle のあいだは起こさない
    assert len(launcher.spawned) == 1


def test_restart_stops_the_loop_and_resumes_with_the_new_code(supervisor, launcher, book):
    supervisor.start(book)
    status = supervisor.restart(book)
    assert status.restarting and book.paths.stop_file.exists()
    assert len(launcher.spawned) == 1  # 止まるまでは起こさない

    launcher.finish(book)
    write_run(book, "r1", "plan", "stopped")
    status = supervisor.tick_book(book)
    assert launcher.spawned[-1] == (book.id, "daemon", "plan")
    assert not book.paths.stop_file.exists()
    assert status.message == "新しいコードで続きから動かしました"
    assert not status.restarting


def test_restart_without_a_live_loop_is_a_start(supervisor, launcher, book):
    supervisor.restart(book)
    assert launcher.spawned == [(book.id, "run", "plan")]


def test_stop_places_the_stop_file_and_does_not_respawn(supervisor, launcher, book):
    supervisor.start(book)
    status = supervisor.stop(book)
    assert status.desired == "stopped" and book.paths.stop_file.exists()
    launcher.finish(book)
    write_run(book, "r1", "plan", "stopped")
    supervisor.tick_book(book)
    assert len(launcher.spawned) == 1


def test_live_pid_falls_back_to_the_lock_written_by_the_loop(supervisor, launcher, book):
    assert supervisor.live_pid(book) is None
    lock = book.paths.runs_dir / "LOCK"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("4242")
    assert supervisor.live_pid(book) is None  # 書かれていても、動いていなければいない
    launcher.alive_pids.add(4242)
    assert supervisor.live_pid(book) == 4242
    lock.write_text("not a number")
    assert supervisor.live_pid(book) is None


def test_outdated_code_compares_the_launcher_code_time_with_the_lock(supervisor, launcher, book):
    lock = book.paths.runs_dir / "LOCK"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("4242")
    launcher.alive_pids.add(4242)
    os.utime(lock, (5_000.0, 5_000.0))
    launcher.code_time = 4_000.0
    assert not supervisor.status(book).code_outdated
    launcher.code_time = 6_000.0
    assert supervisor.status(book).code_outdated
    launcher.alive_pids.clear()
    assert not supervisor.status(book).code_outdated  # 動いていなければ出さない


def test_run_forever_keeps_watching_other_books_after_an_error(book, launcher):
    other = Library(book.root.parent).create("別の本", simulate=True)
    supervisor = Supervisor(Library(book.root.parent), launcher, open_book)
    visited: list[str] = []

    def tick_book(watched: Book):
        visited.append(watched.id)
        if watched.id == book.id:
            raise RuntimeError("この本だけ失敗する")

    supervisor.tick_book = tick_book  # type: ignore[method-assign]

    async def watch_briefly() -> None:
        task = asyncio.create_task(supervisor.run_forever(interval=0.01))
        await asyncio.sleep(0.05)
        task.cancel()

    asyncio.run(watch_briefly())
    assert visited.count(book.id) >= 2 and visited.count(other.id) >= 2


def test_run_forever_survives_a_file_in_the_books_folder(book, launcher):
    (book.root.parent / ".DS_Store").write_bytes(b"\x00")
    supervisor = Supervisor(Library(book.root.parent), launcher, open_book)
    visited: list[str] = []
    supervisor.tick_book = lambda watched: visited.append(watched.id)  # type: ignore[method-assign]

    async def watch_briefly() -> None:
        task = asyncio.create_task(supervisor.run_forever(interval=0.01))
        await asyncio.sleep(0.05)
        assert not task.done()  # 見回りが落ちていない
        task.cancel()

    asyncio.run(watch_briefly())
    assert set(visited) == {book.id}


def test_run_forever_does_not_block_the_event_loop(book, launcher):
    # 見回りが遅くても、画面の要求を受ける流れは止めない（#294）
    supervisor = Supervisor(Library(book.root.parent), launcher, open_book)
    supervisor.tick_book = lambda watched: time.sleep(0.3)  # type: ignore[method-assign]

    async def longest_wait() -> float:
        task = asyncio.create_task(supervisor.run_forever(interval=0.01))
        longest = 0.0
        for _ in range(40):  # 見回りが何回か回るあいだ、ほかの処理がどれだけ待たされるかを測る
            started = time.monotonic()
            await asyncio.sleep(0.01)
            longest = max(longest, time.monotonic() - started)
        task.cancel()
        return longest

    assert asyncio.run(longest_wait()) < 0.15


# ---- 本を消す（ごみ箱に移す） -----------------------------------------------------


def test_move_to_trash_moves_an_idle_book(supervisor, book):
    moved = supervisor.move_to_trash(book)
    assert not book.root.exists()
    assert (moved / "book.json").exists()


def test_move_to_trash_works_after_stop_once_the_loop_has_ended(supervisor, launcher, book):
    supervisor.start(book)
    supervisor.stop(book)
    launcher.finish(book)
    supervisor.move_to_trash(book)
    assert not book.root.exists()


@pytest.mark.parametrize(
    ("setup", "reason"),
    [
        ("alive", "ループが動いています"),
        ("lock", "ループが動いています"),
        ("running", "Start で動かす指示になっています"),
        ("intake", "要件定義のエージェントが考えている途中です"),
        ("chat", "チャットのエージェントが考えている途中です"),
    ],
)
def test_move_to_trash_refuses_a_busy_book(supervisor, launcher, book, setup, reason):
    services = open_book(book.root)
    if setup == "alive":
        launcher.running[book.id] = 4242
    elif setup == "lock":
        lock = book.paths.runs_dir / "LOCK"
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text("4242")
        launcher.alive_pids.add(4242)
    elif setup == "running":
        supervisor.save_state(book, desired="running")
    elif setup == "intake":
        services.intake.busy_path.parent.mkdir(parents=True, exist_ok=True)
        services.intake.busy_path.write_text("1")
    elif setup == "chat":
        services.chat.busy_path.parent.mkdir(parents=True, exist_ok=True)
        services.chat.busy_path.write_text("1")

    with pytest.raises(BookBusyError, match=reason):
        supervisor.move_to_trash(book)
    assert (book.paths.meta_path).exists()


def test_a_sweep_with_a_stale_list_does_not_recreate_a_trashed_book(supervisor, launcher, book):
    """見回りが一覧を取ったあとに本が消えても、control.json を書いてフォルダを作り直さない。"""
    stale = [book]  # 見回りが取った一覧（消す前）
    supervisor.move_to_trash(book)
    supervisor.tick_books(stale)
    assert not book.root.exists()
    assert launcher.spawned == []


@pytest.mark.parametrize("operation", ["start", "stop", "restart"])
def test_operations_on_a_trashed_book_do_not_recreate_it(supervisor, book, operation):
    supervisor.move_to_trash(book)
    with pytest.raises(BookMissingError):
        getattr(supervisor, operation)(book)
    assert not book.root.exists()


def test_move_to_trash_waits_for_a_sweep_in_progress(supervisor, book):
    """見回り・Start・Stop と同じロックを取ってから移す。"""
    import threading

    done = threading.Event()

    def trash() -> None:
        supervisor.move_to_trash(book)
        done.set()

    with supervisor.lock:
        worker = threading.Thread(target=trash)
        worker.start()
        assert not done.wait(0.3)  # ロックを持っているあいだは移さない
        assert book.root.exists()
    worker.join(5)
    assert done.is_set()
    assert not book.root.exists()


# ---- 画面のサーバーが古いコードで動いているか -------------------------------------


def test_code_changed_since_compares_with_the_newest_code_time(supervisor, launcher):
    launcher.code_time = 5_000.0
    assert supervisor.code_changed_since(4_999.0)
    assert not supervisor.code_changed_since(5_000.0)
    assert not supervisor.code_changed_since(6_000.0)


async def test_watch_follows_review_returns_and_respects_stop(supervisor, launcher, book, run_plan):
    from .review.test_review_returns import run, scenario

    await run_plan(book.root)
    log = []
    agent = scenario(log, ["【組立】表示", "【設計】配置", "出典の記載"])
    supervisor.start(book)
    for graph in ("write", "plan", "write", "finish"):
        assert launcher.spawned[-1] == (book.id, "run", graph)
        await run(book.root, graph, agent)
        launcher.finish(book)
        if len(launcher.spawned) == 1:
            supervisor.stop(book)
            supervisor.tick_book(book)
            assert len(launcher.spawned) == 1
            supervisor.start(book)
        else:
            supervisor.tick_book(book)
    supervisor.tick_book(book)
    assert [row[2] for row in launcher.spawned] == ["write", "plan", "write", "finish", "revise"]
    await run(book.root, "revise", agent)
    launcher.finish(book)
    supervisor.tick_book(book)
    supervisor.tick_book(book)
    assert len(launcher.spawned) == 5
    assert open_book(book.root).progress.progress().find("ch01").status == "needs_human"
