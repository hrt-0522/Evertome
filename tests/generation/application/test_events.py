"""変化のイベントの列と、本のフォルダの見回り（#150）。"""

import asyncio
from dataclasses import dataclass, field
from pathlib import Path

from evertome.generation.application.events import ChangeWatcher, EventLog
from evertome.generation.domain.book import Book


def test_the_log_numbers_events_and_replays_what_it_still_remembers():
    log = EventLog(capacity=3, first_id=100)
    assert log.last_id == 99
    for book_id in ("a", "b", "c", "d"):
        log.publish("book.updated", book_id, {})
    assert log.last_id == 103
    assert [event.book_id for event in log.after(101) or []] == ["c", "d"]
    assert log.after(103) == []
    # 覚えている範囲（101〜103）より前と、まだない番号は、全部を読み直してもらう
    assert log.after(99) is None
    assert log.after(104) is None
    assert log.after(100) is not None


def test_a_subscriber_that_falls_behind_is_marked_for_resync():
    async def scenario():
        log = EventLog(first_id=1)
        with log.subscription() as subscriber:
            subscriber.queue = asyncio.Queue(maxsize=1)
            log.publish("chat.updated", "a", {})
            log.publish("chat.updated", "a", {})
            assert subscriber.overflowed
        assert not log.subscribers

    asyncio.run(scenario())


@dataclass
class FakeCatalog:
    books_by_id: dict[str, Book] = field(default_factory=dict)

    def books(self) -> list[Book]:
        return list(self.books_by_id.values())


@dataclass
class FakeProbe:
    marks: dict[str, tuple[int, ...]]

    def fingerprints(self) -> dict[str, tuple[int, ...]]:
        return dict(self.marks)


def book(book_id: str) -> Book:
    return Book(id=book_id, name=book_id, root=Path(book_id), simulate=True, created_at="")


def test_the_watcher_turns_changed_marks_into_events():
    probes = {"a": FakeProbe({"book": (1,), "chat": (1,), "run/r1": (1,), "spans/r1": (1,)})}
    catalog = FakeCatalog({"a": book("a")})
    server = {"code_outdated": False, "login": "ok"}
    log = EventLog(first_id=1)
    watcher = ChangeWatcher(
        log, catalog, lambda b: probes[b.id], lambda: dict(server), server_every=1
    )  # type: ignore[arg-type]

    assert asyncio.run(watcher.scan()) == []  # 最初は覚えるだけ

    probes["a"].marks.update({"chat": (2,), "spans/r1": (2,), "job/job-1": (1,)})
    server["login"] = "expired"
    events = asyncio.run(watcher.scan())
    assert [(event.type, event.book_id, event.data) for event in events] == [
        ("chat.updated", "a", {}),
        ("run.spans_appended", "a", {"run_id": "r1"}),
        ("job.updated", "a", {"job_id": "job-1"}),
        ("server.updated", None, {"changed": ["login"]}),
    ]

    probes["b"] = FakeProbe({"book": (1,)})
    catalog.books_by_id = {"b": book("b")}
    events = asyncio.run(watcher.scan())
    assert [(event.type, event.book_id, event.data) for event in events] == [
        ("book.updated", "b", {"created": True}),
        ("book.updated", "a", {"deleted": True}),
    ]
    assert asyncio.run(watcher.scan()) == []
