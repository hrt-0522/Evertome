"""変化をイベントとして全部の入口に届ける（#150。docs/design/api.md 4 節）。

- EventLog：通し番号を付けたイベントを、新しい方から CAPACITY 個だけ覚えておき、
  つないでいる相手（SSE の 1 本ずつ）に配る。切れた相手は、最後に受けた番号の続きから受け取れる。
  覚えている範囲より前なら「全部読み直して」（resync）を返す
- ChangeWatcher：本のフォルダの印（domain/ports.py の ChangeProbe）を見回り、変わったところの
  イベントを出す。ループは別のプロセスで動き、ファイルに書くので、書いた側から知らせてもらうのでは
  なく、置き場の変化を見る（ワーカーを分けても同じ仕組みで届く。#270）

イベントは「何が変わったか」だけを運ぶ（中身は小さい）。受けた側は GET で読み直す。
"""

import asyncio
import logging
import time
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Literal, get_args

from textbook_creator.common.files import now_iso
from textbook_creator.domain.book import Book
from textbook_creator.domain.ports import BookCatalog, ChangeProbe, Fingerprint

logger = logging.getLogger(__name__)

EventType = Literal[
    "book.updated",
    "loop.changed",
    "run.updated",
    "run.spans_appended",
    "job.updated",
    "intake.updated",
    "chat.updated",
    "revisions.updated",
    "ledger.updated",
    "versions.updated",
    "notification.created",
    "server.updated",
]
EVENT_TYPES: tuple[EventType, ...] = get_args(EventType)

# 印の鍵 → イベントの種類（鍵の意味は domain/ports.py の ChangeProbe）
TOPIC_EVENTS: dict[str, EventType] = {
    "book": "book.updated",
    "loop": "loop.changed",
    "intake": "intake.updated",
    "chat": "chat.updated",
    "revisions": "revisions.updated",
    "ledger": "ledger.updated",
    "versions": "versions.updated",
    "notifications": "notification.created",
}
# 鍵の頭 → イベントの種類と、中身に入れる ID の名前
ITEM_EVENTS: dict[str, tuple[EventType, str]] = {
    "run/": ("run.updated", "run_id"),
    "spans/": ("run.spans_appended", "run_id"),
    "job/": ("job.updated", "job_id"),
}

CAPACITY = 2000  # 覚えておくイベントの数（切れてもこの範囲なら続きから届く）
SUBSCRIBER_BACKLOG = 2000  # 配り切れずにたまってよい数。超えた相手には resync を送る


@dataclass(frozen=True)
class Event:
    id: int
    type: EventType
    book_id: str | None
    data: dict[str, Any]
    time: str

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "book_id": self.book_id,
            "data": self.data,
            "time": self.time,
        }


@dataclass(eq=False)  # 相手ごとに別のもの（集合に入れるので、中身ではなく ID で見分ける）
class Subscriber:
    queue: asyncio.Queue[Event] = field(
        default_factory=lambda: asyncio.Queue(maxsize=SUBSCRIBER_BACKLOG)
    )
    overflowed: bool = False  # 配り切れずに捨てた。次に受け取るとき resync を送る


class EventLog:
    def __init__(self, capacity: int = CAPACITY, first_id: int | None = None) -> None:
        # 通し番号は起動した時刻（ミリ秒）から数える。起こし直しても番号は前より大きくなり、
        # 前のサーバーの番号を Last-Event-ID で渡されても「覚えている範囲より前」と分かる
        self.next_id = first_id if first_id is not None else time.time_ns() // 1_000_000
        self.buffer: deque[Event] = deque(maxlen=capacity)
        self.subscribers: set[Subscriber] = set()

    @property
    def last_id(self) -> int:
        """いちばん新しいイベントの番号（まだ何もなければ、その一つ前）。"""
        return self.next_id - 1

    def publish(self, type: EventType, book_id: str | None, data: dict[str, Any]) -> Event:
        event = Event(self.next_id, type, book_id, data, now_iso())
        self.next_id += 1
        self.buffer.append(event)
        for subscriber in self.subscribers:
            if subscriber.overflowed:
                continue
            try:
                subscriber.queue.put_nowait(event)
            except asyncio.QueueFull:
                subscriber.overflowed = True
        return event

    def after(self, last_id: int) -> list[Event] | None:
        """last_id より後のイベント。覚えている範囲より前（か、知らない番号）なら None。"""
        if last_id > self.last_id:
            return None
        oldest = self.buffer[0].id if self.buffer else self.next_id
        if last_id < oldest - 1:
            return None
        return [event for event in self.buffer if event.id > last_id]

    @contextmanager
    def subscription(self) -> Iterator[Subscriber]:
        subscriber = Subscriber()
        self.subscribers.add(subscriber)
        try:
            yield subscriber
        finally:
            self.subscribers.discard(subscriber)


@dataclass
class ChangeWatcher:
    """本のフォルダの印を見回り、変わったところのイベントを出す。

    最初の見回りは印を覚えるだけ。本が増えたら book.updated、消えたら book.updated（deleted）。
    サーバーの様子（server_state）は server_every 回に 1 回だけ見る
    （コードの更新時刻を探すのが重い）。
    """

    log: EventLog
    catalog: BookCatalog
    probe_for: Callable[[Book], ChangeProbe]
    server_state: Callable[[], dict[str, Any]]
    server_every: int = 5
    seen: dict[str, dict[str, Fingerprint]] = field(default_factory=dict)
    server_seen: dict[str, Any] | None = None
    scans: int = 0

    def collect(self) -> tuple[dict[str, dict[str, Fingerprint]], dict[str, Any] | None]:
        """ファイルを見る部分（別のスレッドで動かす）。"""
        books = {}
        for book in self.catalog.books():
            try:
                books[book.id] = self.probe_for(book).fingerprints()
            except OSError:  # 消している途中の本などは、次の見回りで見る
                logger.debug("本の印を読めませんでした：%s", book.id, exc_info=True)
        server = self.server_state() if self.scans % self.server_every == 0 else None
        return books, server

    def apply(
        self, books: dict[str, dict[str, Fingerprint]], server: dict[str, Any] | None
    ) -> list[Event]:
        """前の見回りと比べてイベントを出す（イベントの列はスレッドをまたがないので、こちらで動かす）。"""
        first = self.scans == 0
        self.scans += 1
        events: list[Event] = []
        if not first:
            for book_id, marks in books.items():
                events += self.compare(book_id, self.seen.get(book_id), marks)
            for book_id in self.seen.keys() - books.keys():
                events.append(self.log.publish("book.updated", book_id, {"deleted": True}))
        self.seen = books
        if server is not None:
            if self.server_seen is not None:
                changed = sorted(key for key in server if server[key] != self.server_seen.get(key))
                if changed:
                    events.append(self.log.publish("server.updated", None, {"changed": changed}))
            self.server_seen = server
        return events

    def compare(
        self, book_id: str, before: dict[str, Fingerprint] | None, after: dict[str, Fingerprint]
    ) -> list[Event]:
        if before is None:
            return [self.log.publish("book.updated", book_id, {"created": True})]
        events = []
        for key, value in after.items():
            if before.get(key) == value:
                continue
            if key in TOPIC_EVENTS:
                events.append(self.log.publish(TOPIC_EVENTS[key], book_id, {}))
                continue
            for prefix, (event_type, id_name) in ITEM_EVENTS.items():
                if key.startswith(prefix):
                    item_id = key.removeprefix(prefix)
                    events.append(self.log.publish(event_type, book_id, {id_name: item_id}))
        return events

    async def scan(self) -> list[Event]:
        books, server = await asyncio.to_thread(self.collect)
        return self.apply(books, server)

    async def run_forever(self, interval: float = 1.0) -> None:
        while True:
            try:
                await self.scan()
            except Exception:  # 見回りの失敗でサーバーは止めない。次の見回りでまた見る
                logger.exception("変化の見回りに失敗しました")
            await asyncio.sleep(interval)
