"""実行を読む API（読むだけ）。

画面の配信と、本の登録・Start・Stop・要件定義は操作のサーバー（textbook_creator.server.server）が持つ。
ここは runs/ のファイルを読む口だけを作る。
"""

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse

from textbook_creator.workflow.runtime.reader import RunReader, UnknownRunError
from textbook_creator.workflow.tracing.metrics import aggregate

STATIC_DIR = Path(__file__).parent / "static"  # 画面（frontend をビルドしたもの）


def run_router(get_reader: Callable[..., Any], poll_seconds: float = 1.0) -> APIRouter:
    """実行を読む API。get_reader は RunReader を返す FastAPI の依存関係
    （ひとつの本なら固定、操作のサーバーなら本の ID から選ぶ）。"""
    router = APIRouter()

    def guard(reader: RunReader, run_id: str) -> None:
        try:
            reader.run_dir(run_id)
        except UnknownRunError as error:
            raise HTTPException(404, f"実行がありません：{run_id}") from error

    @router.get("/runs")
    def list_runs(reader: Annotated[RunReader, Depends(get_reader)]) -> list[dict[str, Any]]:
        return reader.list_runs()

    @router.get("/runs/{run_id}")
    def run_detail(
        reader: Annotated[RunReader, Depends(get_reader)], run_id: str
    ) -> dict[str, Any]:
        guard(reader, run_id)
        return reader.detail(run_id)

    @router.get("/runs/{run_id}/spans")
    def run_spans(
        reader: Annotated[RunReader, Depends(get_reader)], run_id: str, offset: int = 0
    ) -> dict[str, Any]:
        guard(reader, run_id)
        spans, next_offset = reader.spans(run_id, max(0, offset))
        return {"spans": spans, "offset": next_offset}

    @router.get("/runs/{run_id}/metrics")
    def run_metrics(
        reader: Annotated[RunReader, Depends(get_reader)], run_id: str
    ) -> dict[str, Any]:
        guard(reader, run_id)
        detail = reader.detail(run_id)
        metrics = aggregate(reader.spans(run_id)[0])
        metrics["edges"] = (detail.get("checkpoint") or {}).get("edge_counts", {})
        return metrics

    @router.get("/runs/{run_id}/sessions/{log_name}")
    def session_log(
        reader: Annotated[RunReader, Depends(get_reader)],
        run_id: str,
        log_name: str,
        tail: int = 300,
    ) -> list[Any]:
        guard(reader, run_id)
        try:
            return reader.session_log(run_id, log_name, min(max(tail, 1), 5000))
        except UnknownRunError as error:
            raise HTTPException(404, "ログがありません") from error

    @router.get("/runs/{run_id}/stream")
    async def stream(
        reader: Annotated[RunReader, Depends(get_reader)],
        run_id: str,
        request: Request,
        offset: int = 0,
    ) -> StreamingResponse:
        guard(reader, run_id)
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
    app = FastAPI(title="graphloop dashboard", docs_url="/api/docs", redoc_url=None)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "runs_dir": str(reader.runs_dir)}

    app.include_router(run_router(lambda: reader, poll_seconds), prefix="/api")
    return app


def sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


async def watch(
    reader: RunReader, run_id: str, request: Request, offset: int, poll_seconds: float
) -> AsyncIterator[str]:
    """ファイルが変わったら、その中身を Server-Sent Events で送る。"""
    previous: dict[str, tuple[int, int]] = {}
    yield sse("hello", {"run_id": run_id})
    while not await request.is_disconnected():
        current = reader.signature(run_id)
        detail = None
        for name in ("run.json", "checkpoint.json", "live.json", "domain.json"):
            if current[name] != previous.get(name):
                detail = detail or reader.detail(run_id)
                yield sse(name.removesuffix(".json"), detail[name.removesuffix(".json")])
        if current["spans.jsonl"] != previous.get("spans.jsonl"):
            spans, offset = reader.spans(run_id, offset)
            if spans:
                yield sse("spans", {"spans": spans, "offset": offset})
        previous = current
        await asyncio.sleep(poll_seconds)
