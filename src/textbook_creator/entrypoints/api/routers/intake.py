"""要件定義：エージェントとの対話（裏で動かす）、要件書の下書きの書き換え、版の確定。"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException

from textbook_creator.application import books
from textbook_creator.application.app import PLAN_GRAPH
from textbook_creator.domain.book import Book
from textbook_creator.entrypoints.api.deps import ApiContext, Context, protected

router = APIRouter()


def intake_state(ctx: ApiContext, book: Book) -> dict[str, Any]:
    state = books.intake(ctx.services(book), book.simulate).start().to_json()
    state["busy"] = ctx.intake_jobs.busy(book.id) or state.get("busy", False)
    state["error"] = ctx.intake_jobs.error(book.id)
    return state


@router.get("/api/books/{book_id}/intake")
def get_intake(ctx: Context, book_id: str) -> dict[str, Any]:
    return intake_state(ctx, ctx.book_or_404(book_id))


@router.post("/api/books/{book_id}/intake/answer", dependencies=protected)
async def answer(ctx: Context, book_id: str, payload: Annotated[dict[str, Any], Body()]):
    book = ctx.book_or_404(book_id)
    if ctx.intake_jobs.busy(book.id):
        raise HTTPException(409, "エージェントが考えている途中です")

    async def turn() -> None:
        await books.intake(ctx.services(book), book.simulate).answer(
            payload.get("answers", {}), payload.get("text", "")
        )

    await ctx.intake_jobs.start(book.id, turn)
    return intake_state(ctx, book)


@router.put("/api/books/{book_id}/intake/draft", dependencies=protected)
def edit_draft(ctx: Context, book_id: str, draft: Annotated[dict[str, Any], Body()]):
    book = ctx.book_or_404(book_id)
    books.intake(ctx.services(book), book.simulate).edit_draft(draft)
    return intake_state(ctx, book)


@router.post("/api/books/{book_id}/intake/commit", dependencies=protected)
def commit(ctx: Context, book_id: str):
    """要件書の版を確定して、計画の新しい実行を始める（ここで制御がグラフに移る）。"""
    book = ctx.book_or_404(book_id)
    try:
        version = books.intake(ctx.services(book), book.simulate).commit()
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    status = ctx.supervisor.start(book, fresh=True, graph=PLAN_GRAPH)
    return {"version": version, "status": status.to_json()}
