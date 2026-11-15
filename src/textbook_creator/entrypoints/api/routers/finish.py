"""仕上げの確認：仕上げの状態と報告・差分、完成にする、章を実行に戻す。"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException

from textbook_creator.application.books import finish_view
from textbook_creator.entrypoints.api.deps import Context, protected

router = APIRouter()


@router.get("/api/books/{book_id}/finish")
def get_finish(ctx: Context, book_id: str) -> dict[str, Any]:
    return finish_view(ctx.services(ctx.book_or_404(book_id)))


@router.post("/api/books/{book_id}/finish/complete", dependencies=protected)
def complete_finish(ctx: Context, book_id: str, note: Annotated[str, Body(embed=True)] = ""):
    """人が完成にする（ここから修正フェーズ）。"""
    services = ctx.services(ctx.book_or_404(book_id))
    try:
        services.finish.complete(note)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return finish_view(services)


@router.post("/api/books/{book_id}/finish/reopen", dependencies=protected)
def reopen_finish(
    ctx: Context,
    book_id: str,
    chapters: Annotated[list[str], Body()],
    reason: Annotated[str, Body()],
):
    """章を実行に戻す。戻した章を書き終えたら、もう一度仕上げる。"""
    services = ctx.services(ctx.book_or_404(book_id))
    try:
        services.finish.reopen_chapters(chapters, reason)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return finish_view(services)
