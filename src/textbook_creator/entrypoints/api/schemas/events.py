"""変化のイベントの型（#150。docs/design/api.md 4 節）。"""

from typing import Annotated

from fastapi import Header
from pydantic import Field

from textbook_creator.application.events import Event, EventType
from textbook_creator.entrypoints.api.schemas.common import ApiModel

# SSE が切れて、つなぎ直すときにブラウザが送る、最後に受けたイベントの番号
# （None を許す型にすると、約束の上で文字列 "null" も通ってしまうので、空を「付けない」とする）
LastEventId = Annotated[
    str,
    Header(
        alias="Last-Event-ID",
        pattern=r"^(?:[0-9]{1,20})?$",
        description="最後に受けたイベントの番号。続きから送る（覚えている範囲より前なら resync）",
    ),
]


class EventData(ApiModel):
    """イベントの小さな中身。種類によって使う項目が違い、使わない項目は null。"""

    run_id: str | None = Field(None, description="run.updated・run.spans_appended の実行")
    job_id: str | None = Field(None, description="job.updated の仕事")
    created: bool | None = Field(None, description="book.updated：本が増えた")
    deleted: bool | None = Field(None, description="book.updated：本が消えた")
    changed: list[str] | None = Field(
        None, description="server.updated：変わったもの（code_outdated・login）"
    )


class EventMessage(ApiModel):
    """変化のイベント。何が変わったかだけを運ぶ。受けた側は、その資源を GET で読み直す。"""

    id: int = Field(description="通し番号（大きいほど新しい。起こし直しても前より大きい）")
    type: EventType
    book_id: str | None = Field(description="どの本か（サーバー全体のことなら null）")
    data: EventData
    time: str

    @staticmethod
    def of_event(event: Event) -> "EventMessage":
        return EventMessage(
            id=event.id,
            type=event.type,
            book_id=event.book_id,
            data=EventData.model_validate(event.data),
            time=event.time,
        )


class EventPage(ApiModel):
    """after より後のイベント（古い順）。"""

    items: list[EventMessage]
    last_event_id: int = Field(description="いちばん新しいイベントの番号。次はこれを after に渡す")
    resync: bool = Field(
        description="after が覚えている範囲より前（か知らない番号）。全部を GET で読み直してから、"
        "last_event_id の続きを受け取る"
    )
