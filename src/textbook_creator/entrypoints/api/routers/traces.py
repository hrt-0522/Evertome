"""本 1 冊のトレース：仕事の単位の一覧（章・役・結果・期間で絞り込み、区切る）と単位 1 つ（#349）。
読むだけ。型は schemas/traces.py。"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from textbook_creator.application import traces
from textbook_creator.application.traces import TraceFilter, TraceResult
from textbook_creator.entrypoints.api.deps import Context
from textbook_creator.entrypoints.api.pagination import DEFAULT_LIMIT, Cursor, Limit, paginate
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.traces import TraceDetail, TracePage
from textbook_creator.workflow.runtime.reader import shared_reader

router = APIRouter()


@router.get("/books/{book_id}/traces")
def list_traces(
    ctx: Context,
    book_id: str,
    unit: Annotated[
        str | None, Query(max_length=100, description="単位（chapter・revision）")
    ] = None,
    chapter_id: Annotated[str | None, Query(max_length=100, description="章の ID")] = None,
    role: Annotated[str | None, Query(max_length=100, description="動いた役")] = None,
    result: Annotated[TraceResult | None, Query(description="結果")] = None,
    since: Annotated[date | None, Query(description="この日（始めた日）から")] = None,
    until: Annotated[date | None, Query(description="この日（始めた日）まで")] = None,
    cursor: Cursor = None,
    limit: Limit = DEFAULT_LIMIT,
) -> TracePage:
    """仕事の単位（章の 1 試行・修正項目の 1 試行）の一覧。新しく始めた順。"""
    book = ctx.book_or_404(book_id)
    query = TraceFilter(
        unit=unit,
        chapter_id=chapter_id,
        role=role,
        result=result,
        since=since.isoformat() if since else None,
        until=until.isoformat() if until else None,
    )
    items = traces.trace_list(shared_reader(book.paths.runs_dir), query)
    page, next_cursor = paginate(
        items, key=traces.sort_key, cursor=cursor, limit=limit, descending=True
    )
    return TracePage.of({"items": page, "next_cursor": next_cursor})


@router.get("/books/{book_id}/traces/{trace_id}")
def get_trace(ctx: Context, book_id: str, trace_id: str) -> TraceDetail:
    """仕事の単位 1 つ：要約・スパン・章の試行なら周ごとの判定。trace_id は一覧の id。"""
    book = ctx.book_or_404(book_id)
    detail = traces.trace_detail(ctx.services(book), shared_reader(book.paths.runs_dir), trace_id)
    if detail is None:
        raise ApiProblem(404, "trace_missing", f"トレースがありません：{trace_id}")
    return TraceDetail.of(detail)
