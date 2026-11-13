"""本ごとの状態のロック（FileStateLock）。プロセス・スレッドのあいだで排他になり、入れ子にできる。"""

import multiprocessing
import threading
import time
from pathlib import Path

import pytest

from textbook_creator.adapters.storage.lock import FileStateLock
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.ports import StateLock


@pytest.fixture
def lock(tmp_path) -> FileStateLock:
    return FileStateLock.for_path(BookPaths(tmp_path).state_lock_path)


def test_keeps_the_port_and_uses_the_lock_file_in_the_book(tmp_path, lock):
    assert isinstance(lock, StateLock)
    with lock.hold():
        assert (tmp_path / ".state.lock").exists()


def test_same_book_gets_the_same_lock_in_a_process(tmp_path):
    first = FileStateLock.for_path(tmp_path / ".state.lock")
    second = FileStateLock.for_path(tmp_path / "sub" / ".." / ".state.lock")
    other = FileStateLock.for_path(tmp_path / "other" / ".state.lock")
    assert first is second
    assert first is not other


def run_with_timeout(target, seconds: float = 5) -> bool:
    """target が seconds 以内に終われば True（止まったまま戻らなければ False）。"""
    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(seconds)
    return not thread.is_alive()


def test_nesting_in_the_same_thread_does_not_stop(lock):
    states = []

    def nested():
        with lock.hold():
            with lock.hold(), lock.hold():
                states.append(lock.held)
            states.append(lock.held)  # 内側を抜けても、外側が持っている
        states.append(lock.held)

    assert run_with_timeout(nested)
    assert states == [True, True, False]


def test_threads_wait_for_each_other(lock):
    """読む → 少し待つ → 書く を 2 つのスレッドで同時にしても、数え上げが消えない。"""
    counter = {"value": 0}

    def add_many():
        for _ in range(50):
            with lock.hold():
                value = counter["value"]
                time.sleep(0.0005)
                counter["value"] = value + 1

    threads = [threading.Thread(target=add_many) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert counter["value"] == 100


def hold_for_a_while(lock_path: str, held, release_log: str) -> None:
    lock = FileStateLock.for_path(Path(lock_path))
    with lock.hold():
        held.set()
        time.sleep(0.5)
        Path(release_log).write_text(str(time.monotonic()))


def test_another_process_waits_until_the_lock_is_released(tmp_path, lock):
    held = multiprocessing.Event()
    release_log = tmp_path / "released"
    holder = multiprocessing.Process(
        target=hold_for_a_while, args=(str(lock.path), held, str(release_log))
    )
    holder.start()
    assert held.wait(10)
    with lock.hold():
        acquired_at = time.monotonic()
        assert release_log.exists()  # ほかのプロセスが放してから取れた
    holder.join(10)
    assert acquired_at >= float(release_log.read_text())


def raise_inside(lock_path: str) -> None:
    lock = FileStateLock.for_path(Path(lock_path))
    try:
        with lock.hold():
            raise RuntimeError("中で落ちた")
    except RuntimeError:
        pass
    time.sleep(2)  # プロセスは生きたまま。ロックだけが放されているはず


def test_lock_is_released_when_the_block_raises(tmp_path, lock):
    process = multiprocessing.Process(target=raise_inside, args=(str(lock.path),))
    process.start()
    time.sleep(0.5)

    def take():
        with lock.hold():
            pass

    assert run_with_timeout(take, seconds=1)
    process.join(10)


def test_different_books_do_not_wait_for_each_other(tmp_path):
    first = FileStateLock.for_path(tmp_path / "book1" / ".state.lock")
    second = FileStateLock.for_path(tmp_path / "book2" / ".state.lock")

    def take_second():
        with second.hold():
            pass

    with first.hold():
        assert run_with_timeout(take_second, seconds=1)
