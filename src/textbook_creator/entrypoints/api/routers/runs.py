"""実行を読む API（読むだけ）。

画面の配信は entrypoints/api/app.py、本の登録・Start・Stop・要件定義はほかのルーターが持つ。
ここは runs/ のファイルを読む口だけを作る
（create_app は、実行のフォルダ 1 つだけを見る小さなサーバー）。
"""

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi.responses import StreamingResponse

from textbook_creator.entrypoints.api.pagination import (
    DEFAULT_LIMIT,
    Cursor,
    Limit,
    decode_cursor,
    encode_cursor,
    paginate,
)
from textbook_creator.entrypoints.api.problems import ApiProblem, install_problem_handlers
from textbook_creator.entrypoints.api.schemas.runs import (
    Checkpoint,
    DomainTable,
    LiveSpans,
    RunDetail,
    RunMetrics,
    RunPage,
    RunRecord,
    SessionLog,
    SpanPage,
)
from textbook_creator.workflow.runtime.reader import (
    InvalidOffsetError,
    RunReader,
    UnknownRunError,
)
from textbook_creator.workflow.tracing.metrics import aggregate

# スパンは 1 つの実行で数千になる。画面は最初に全部を読むので、1 ページを大きめにする
SPAN_LIMIT_DEFAULT = 1000
SPAN_LIMIT_MAX = 5000
SpanLimit = Annotated[int, Query(ge=1, le=SPAN_LIMIT_MAX, description="1 ページのスパンの数")]
SpanCursor = Annotated[
    str | None,
    Query(
        description="前のページ（か stream の spans）の next_cursor。なければ最初から",
        pattern=r"^([0-9a-f]{2})*$",
        max_length=64,
    ),
]

# stream で送るイベントと、その中身の型（OpenAPI の説明に載せる）
STREAM_EVENTS = {
    "run": RunRecord,
    "checkpoint": Checkpoint,
    "live": LiveSpans,
    "domain": DomainTable,
}
STREAM_DESCRIPTION = (
    "イベントの名前と中身：hello（{run_id}）、"
    + "、".join(f"{name}（{model.__name__}）" for name, model in STREAM_EVENTS.items())
    + "、spans（SpanPage。next_cursor は次に読む位置）。ファイルが変わったときだけ送る"
)


def span_offset(cursor: str | None) -> int:
    """スパンの cursor（読んだ位置のバイト数を 16 進にしたもの）を位置に戻す。"""
    if not cursor:
        return 0
    text = decode_cursor(cursor)
    if not text.isascii() or not text.isdigit():
        raise ApiProblem(400, "invalid_cursor", "cursor が読めません。前の答えの値を渡してください")
    return int(text)


def run_router(get_reader: Callable[..., Any], poll_seconds: float = 1.0) -> APIRouter:
    """実行を読む API。get_reader は RunReader を返す FastAPI の依存関係
    （ひとつの本なら固定、操作のサーバーなら本の ID から選ぶ）。型は schemas/runs.py（#146）。"""
    router = APIRouter()

    def guard(reader: RunReader, run_id: str) -> None:
        try:
            reader.run_dir(run_id)
        except UnknownRunError as error:
            raise ApiProblem(404, "run_missing", f"実行がありません：{run_id}") from error

    def span_page(reader: RunReader, run_id: str, offset: int, limit: int | None) -> SpanPage:
        try:
            spans, next_offset, has_more = reader.span_page(run_id, offset, limit)
        except InvalidOffsetError as error:
            raise ApiProblem(
                400, "invalid_cursor", "cursor の位置が読めません。前の答えの値を渡してください"
            ) from error
        return SpanPage.of(
            {"items": spans, "next_cursor": encode_cursor(str(next_offset)), "has_more": has_more}
        )

    @router.get("/runs")
    def list_runs(
        reader: Annotated[RunReader, Depends(get_reader)],
        cursor: Cursor = None,
        limit: Limit = DEFAULT_LIMIT,
    ) -> RunPage:
        """実行の一覧（新しく始めた順）。"""
        page, next_cursor = paginate(
            reader.list_runs(),
            key=lambda run: f"{run['started_at']}\x00{run['run_id']}",
            cursor=cursor,
            limit=limit,
            descending=True,
        )
        return RunPage.of({"items": page, "next_cursor": next_cursor})

    @router.get("/runs/{run_id}")
    def run_detail(reader: Annotated[RunReader, Depends(get_reader)], run_id: str) -> RunDetail:
        """実行の概要：記録・グラフと役・今の位置・開いているスパン・フェーズの表。"""
        guard(reader, run_id)
        return RunDetail.of(reader.detail(run_id))

    @router.get("/runs/{run_id}/spans")
    def run_spans(
        reader: Annotated[RunReader, Depends(get_reader)],
        run_id: str,
        cursor: SpanCursor = None,
        limit: SpanLimit = SPAN_LIMIT_DEFAULT,
    ) -> SpanPage:
        """スパン（記録した順）。続きは next_cursor から読む（増えた分は stream でも届く）。"""
        guard(reader, run_id)
        return span_page(reader, run_id, span_offset(cursor), limit)

    @router.get("/runs/{run_id}/metrics")
    def run_metrics(reader: Annotated[RunReader, Depends(get_reader)], run_id: str) -> RunMetrics:
        """スパンから集計した数（時間・トークン・額・合格までの周の数など）。"""
        guard(reader, run_id)
        detail = reader.detail(run_id)
        metrics = aggregate(reader.spans(run_id)[0])
        metrics["edges"] = (detail.get("checkpoint") or {}).get("edge_counts", {})
        return RunMetrics.of(metrics)

    @router.get("/runs/{run_id}/sessions/{log_name}")
    def session_log(
        reader: Annotated[RunReader, Depends(get_reader)],
        run_id: str,
        log_name: str,
        tail: Annotated[int, Query(ge=1, le=5000, description="終わりから何行")] = 300,
    ) -> SessionLog:
        """エージェントのセッションの生ログ（スパンの graphloop.session_log が指すファイル）。"""
        guard(reader, run_id)
        try:
            entries = reader.session_log(run_id, log_name, tail)
        except UnknownRunError as error:
            raise ApiProblem(404, "log_missing", f"ログがありません：{log_name}") from error
        return SessionLog.of({"entries": entries})

    @router.get(
        "/runs/{run_id}/stream",
        response_class=StreamingResponse,
        responses={
            200: {
                "description": STREAM_DESCRIPTION,
                "content": {"text/event-stream": {"schema": {"type": "string"}}},
            }
        },
    )
    async def stream(
        reader: Annotated[RunReader, Depends(get_reader)],
        run_id: str,
        request: Request,
        cursor: SpanCursor = None,
    ) -> StreamingResponse:
        """実行の変化を Server-Sent Events で受け取る（docs/design/api.md 4 節）。"""
        guard(reader, run_id)
        offset = span_offset(cursor)
        span_page(reader, run_id, offset, 1)  # 位置が読めるかを、流し始める前に確かめる
        events = watch(reader, run_id, request, offset, poll_seconds)
        return StreamingResponse(
            events,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return router


def create_app(runs_dir: Path, poll_seconds: float = 1.0) -> FastAPI:
    """ひとつの runs/ だけを読む API（テストと、領域を登録せずに見るとき）。"""
    reader = RunReader(runs_dir)
    app = FastAPI(title="graphloop dashboard", docs_url="/api/v1/docs", redoc_url=None)
    install_problem_handlers(app)

    @app.get("/api/v1/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "runs_dir": str(reader.runs_dir)}

    app.include_router(run_router(lambda: reader, poll_seconds), prefix="/api/v1")
    return app


def sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


async def watch(
    reader: RunReader, run_id: str, request: Request, offset: int, poll_seconds: float
) -> AsyncIterator[str]:
    """ファイルが変わったら、その中身を Server-Sent Events で送る（中身は API の型に通す）。"""
    previous: dict[str, tuple[int, int]] = {}
    yield sse("hello", {"run_id": run_id})
    while not await request.is_disconnected():
        current = reader.signature(run_id)
        detail = None
        for key, model in STREAM_EVENTS.items():
            name = f"{key}.json"
            if current[name] != previous.get(name):
                detail = detail or reader.detail(run_id)
                value = detail[key]
                yield sse(key, None if value is None else model.of(value).model_dump(mode="json"))
        if current["spans.jsonl"] != previous.get("spans.jsonl"):
            spans, next_offset, _ = reader.span_page(run_id, offset)
            if spans:
                page = SpanPage.of(
                    {
                        "items": spans,
                        "next_cursor": encode_cursor(str(next_offset)),
                        "has_more": False,
                    }
                )
                offset = next_offset
                yield sse("spans", page.model_dump(mode="json"))
        previous = current
        await asyncio.sleep(poll_seconds)
