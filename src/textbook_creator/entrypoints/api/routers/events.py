"""変化のイベント（#150。docs/design/api.md 4 節）。

型は schemas/events.py、仕組みは application/events.py。

GET /events は 1 本で 2 通りに答える。
- Accept: text/event-stream（ブラウザの EventSource など）：Server-Sent Events で流し続ける
- それ以外：after より後のイベントを JSON で返す（流しっぱなしにできない CLI・MCP が使う）
"""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse

from textbook_creator.application.events import Event, EventLog
from textbook_creator.entrypoints.api.deps import Context
from textbook_creator.entrypoints.api.schemas.events import EventMessage, EventPage, LastEventId

router = APIRouter()

HEARTBEAT_SECONDS = 15.0  # この間イベントがなければ、空の知らせ（コメント行）を送る
RETRY_MILLISECONDS = 3000  # 切れたら、ブラウザがつなぎ直すまでの間
EVENT_LIMIT_MAX = 1000

BookFilter = Annotated[
    str | None, Query(description="この本のイベントと、サーバー全体のイベントだけ")
]
After = Annotated[
    str | None,
    Query(
        pattern=r"^[0-9]{1,20}$",
        description=(
            "この番号より後から。ないとき、JSON は今の番号だけを返し、SSE はこれから先を流す"
        ),
    ),
]

STREAM_DESCRIPTION = (
    "Accept: text/event-stream のとき、Server-Sent Events で流し続ける。1 件は "
    "`id: 番号`・`event: 種類`・`data: EventMessage の JSON`。覚えている範囲より前から"
    "続けようとしたときは `event: resync`（全部を読み直す）を先に送る。15 秒ごとに空の知らせ"
    "（`: keepalive`）を送る"
)


def wants_stream(request: Request) -> bool:
    return "text/event-stream" in request.headers.get("accept", "")


def visible(event: Event, book_id: str | None) -> bool:
    return book_id is None or event.book_id in (None, book_id)


def sse(event: Event) -> str:
    data = EventMessage.of_event(event).model_dump_json()
    return f"id: {event.id}\nevent: {event.type}\ndata: {data}\n\n"


def resync(log: EventLog) -> str:
    data = json.dumps({"last_event_id": log.last_id})
    return f"id: {log.last_id}\nevent: resync\ndata: {data}\n\n"


async def stream(
    log: EventLog, book_id: str | None, start: int | None, heartbeat: float
) -> AsyncIterator[str]:
    """start より後のイベントを流し続ける（切れると、StreamingResponse がここを止める）。"""
    with log.subscription() as subscriber:
        yield f"retry: {RETRY_MILLISECONDS}\n\n"
        sent = log.last_id
        if start is not None:
            replay = log.after(start)
            if replay is None:
                yield resync(log)
            else:
                for event in replay:
                    if visible(event, book_id):
                        yield sse(event)
        while True:
            try:
                event = await asyncio.wait_for(subscriber.queue.get(), timeout=heartbeat)
            except TimeoutError:
                yield ": keepalive\n\n"
                continue
            if subscriber.overflowed:  # 配り切れなかった。読み直してもらい、新しい番号から続ける
                while not subscriber.queue.empty():
                    subscriber.queue.get_nowait()
                subscriber.overflowed = False
                sent = log.last_id
                yield resync(log)
                continue
            if event.id <= sent:  # 読み直しで送った分（受け取り始めと重なる分）
                continue
            sent = event.id
            if visible(event, book_id):
                yield sse(event)


@router.get(
    "/events",
    responses={
        200: {
            "description": STREAM_DESCRIPTION,
            "content": {"text/event-stream": {"schema": {"type": "string"}}},
        }
    },
)
async def list_events(
    ctx: Context,
    request: Request,
    book_id: BookFilter = None,
    after: After = None,
    limit: Annotated[int, Query(ge=1, le=EVENT_LIMIT_MAX, description="返す数")] = 100,
    last_event_id: LastEventId = "",
) -> EventPage:
    """変化のイベント。受けた側は、知らせが来た資源を GET で読み直す。

    つなぐ前に JSON で last_event_id を受け取り、資源を読んでから、その番号を after にして
    SSE でつなぐと、読んだあとの変化を取りこぼさない。
    """
    if book_id is not None:
        ctx.book_or_404(book_id)
    log = ctx.events
    given = last_event_id or after
    start = int(given) if given else None
    if wants_stream(request):
        return StreamingResponse(  # type: ignore[return-value]
            stream(log, book_id, start, HEARTBEAT_SECONDS),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    if start is None:
        return EventPage(items=[], last_event_id=log.last_id, resync=False)
    found = log.after(start)
    if found is None:
        return EventPage(items=[], last_event_id=log.last_id, resync=True)
    items = [EventMessage.of_event(event) for event in found if visible(event, book_id)]
    items = items[:limit]
    last = items[-1].id if len(items) == limit else log.last_id
    return EventPage(items=items, last_event_id=last, resync=False)
