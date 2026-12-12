"""トレース：仕事の単位（章の 1 試行・修正項目の 1 試行）の一覧と単位 1 つ。

本 1 冊（#349）と、全部の本をまたいだ一覧（#380）。絞り込みは同じで、区切って返す。
読むだけ。型は schemas/traces.py。"""

import re
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BeforeValidator

from textbook_creator.application import traces
from textbook_creator.application.traces import BookRuns, TraceFilter, TraceResult
from textbook_creator.domain.book import Book
from textbook_creator.entrypoints.api.deps import Context
from textbook_creator.entrypoints.api.pagination import DEFAULT_LIMIT, Cursor, Limit, paginate
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.traces import TraceDetail, TracePage
from textbook_creator.workflow.runtime.reader import shared_reader

router = APIRouter()

ISO_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def iso_day(value: object) -> object:
    """日付は YYYY-MM-DD だけ受け付ける（Pydantic は「0」のような数を時刻として読んでしまう）。"""
    if isinstance(value, str) and not ISO_DAY.fullmatch(value):
        raise ValueError("日付は YYYY-MM-DD で書いてください")
    return value


Day = Annotated[date, BeforeValidator(iso_day)]


def trace_filter(
    unit: Annotated[
        str | None, Query(max_length=100, description="単位（chapter・revision）")
    ] = None,
    chapter_id: Annotated[str | None, Query(max_length=100, description="章の ID")] = None,
    role: Annotated[str | None, Query(max_length=100, description="動いた役")] = None,
    result: Annotated[TraceResult | None, Query(description="結果")] = None,
    since: Annotated[Day | None, Query(description="この日（始めた日）から")] = None,
    until: Annotated[Day | None, Query(description="この日（始めた日）まで")] = None,
) -> TraceFilter:
    return TraceFilter(
        unit=unit,
        chapter_id=chapter_id,
        role=role,
        result=result,
        since=since.isoformat() if since else None,
        until=until.isoformat() if until else None,
    )


Filter = Annotated[TraceFilter, Depends(trace_filter)]


def runs_of(book: Book) -> BookRuns:
    return BookRuns(book.id, book.name, shared_reader(book.paths.runs_dir))


def page_of(items: list[dict], cursor: str | None, limit: int) -> TracePage:
    page, next_cursor = paginate(
        items, key=traces.sort_key, cursor=cursor, limit=limit, descending=True
    )
    return TracePage.of({"items": page, "next_cursor": next_cursor})


@router.get("/traces")
def list_library_traces(
    ctx: Context, query: Filter, cursor: Cursor = None, limit: Limit = DEFAULT_LIMIT
) -> TracePage:
    """全部の本の仕事の単位。新しく始めた順（#380）。"""
    sources = [runs_of(book) for book in ctx.catalog.books()]
    return page_of(traces.library_trace_list(sources, query), cursor, limit)


@router.get("/books/{book_id}/traces")
def list_traces(
    ctx: Context, book_id: str, query: Filter, cursor: Cursor = None, limit: Limit = DEFAULT_LIMIT
) -> TracePage:
    """本 1 冊の仕事の単位（章の 1 試行・修正項目の 1 試行）。新しく始めた順。"""
    book = ctx.book_or_404(book_id)
    return page_of(traces.trace_list(runs_of(book), query), cursor, limit)


@router.get("/books/{book_id}/traces/{trace_id}")
def get_trace(ctx: Context, book_id: str, trace_id: str) -> TraceDetail:
    """仕事の単位 1 つ：要約・スパン・章の試行なら周ごとの判定。trace_id は一覧の id。"""
    book = ctx.book_or_404(book_id)
    detail = traces.trace_detail(ctx.services(book), runs_of(book), trace_id)
    if detail is None:
        raise ApiProblem(404, "trace_missing", f"トレースがありません：{trace_id}")
    return TraceDetail.of(detail)
