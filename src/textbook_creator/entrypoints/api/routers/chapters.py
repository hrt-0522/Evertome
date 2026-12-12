"""章：一覧（状態・試行の数・言葉で絞り込み、サーバーで区切る）と章 1 つの詳細（#359）。読むだけ。
型は schemas/chapters.py。"""

from typing import Annotated

from fastapi import APIRouter, Query

from textbook_creator.application import chapters
from textbook_creator.application.chapters import ChapterFilter
from textbook_creator.entrypoints.api.deps import Context
from textbook_creator.entrypoints.api.pagination import (
    DEFAULT_LIMIT,
    Cursor,
    Limit,
    paginate,
)
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.chapters import ChapterDetail, ChapterPage

router = APIRouter()


@router.get("/books/{book_id}/chapters")
def list_chapters(
    ctx: Context,
    book_id: str,
    status: Annotated[ChapterFilter | None, Query(description="状態（waiting は素材待ち）")] = None,
    min_attempts: Annotated[int, Query(ge=0, le=100, description="試行の数がこれ以上")] = 0,
    q: Annotated[str, Query(max_length=200, description="ID・題・最後の結果に含む言葉")] = "",
    cursor: Cursor = None,
    limit: Limit = DEFAULT_LIMIT,
) -> ChapterPage:
    """章の一覧（設計書の並び順）。数（counts）は絞り込みによらず本の全部。"""
    services = ctx.services(ctx.book_or_404(book_id))
    view = chapters.chapters_view(services, status=status, min_attempts=min_attempts, words=q)
    # 設計書の並びの位置を鍵にする（章の ID の順は、並び順と合わないことがある）
    positions = view.pop("positions")
    page, next_cursor = paginate(
        view["items"],
        key=lambda item: f"{positions[item['id']]:08d}",
        cursor=cursor,
        limit=limit,
    )
    return ChapterPage.of({**view, "items": page, "next_cursor": next_cursor})


@router.get("/books/{book_id}/chapters/{chapter_id}")
def get_chapter(ctx: Context, book_id: str, chapter_id: str) -> ChapterDetail:
    """章 1 つ：今の様子・周ごとの判定・この章の修正項目。"""
    services = ctx.services(ctx.book_or_404(book_id))
    detail = chapters.chapter_detail(services, chapter_id)
    if detail is None:
        raise ApiProblem(404, "chapter_missing", f"章がありません：{chapter_id}")
    return ChapterDetail.of(detail)
