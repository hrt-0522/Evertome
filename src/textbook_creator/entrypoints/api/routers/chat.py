"""右のチャット欄。

使い方の説明役。「修正」のページでは修正の聞き取り役も兼ね、修正項目の案を返す（docs/design/chat.md）。
"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException

from textbook_creator.application.chat.turn import ChatError, ChatTurnRunner
from textbook_creator.domain.book import Book
from textbook_creator.domain.revisions import RevisionError
from textbook_creator.entrypoints.api.deps import ApiContext, Context, protected

router = APIRouter()


def chat_runner(ctx: ApiContext, book: Book) -> ChatTurnRunner:
    return ChatTurnRunner(ctx.services(book), simulate=book.simulate)


def chat_state(ctx: ApiContext, book: Book) -> dict[str, Any]:
    state = chat_runner(ctx, book).state()
    state["busy"] = ctx.chat_jobs.busy(book.id) or state["busy"]
    state["error"] = ctx.chat_jobs.error(book.id)
    return state


@router.get("/api/books/{book_id}/chat")
def get_chat(ctx: Context, book_id: str) -> dict[str, Any]:
    return chat_state(ctx, ctx.book_or_404(book_id))


@router.post("/api/books/{book_id}/chat/message", dependencies=protected)
async def chat_message(ctx: Context, book_id: str, payload: Annotated[dict[str, Any], Body()]):
    """発言（または聞き返しへの答え）を送る。page は今開いている画面のページ。"""
    book = ctx.book_or_404(book_id)
    if ctx.chat_jobs.busy(book.id):
        raise HTTPException(409, "エージェントが考えている途中です")
    text = str(payload.get("text", "")).strip()
    answers = payload.get("answers") or {}
    if not text and not answers:
        raise HTTPException(400, "何か書いてください")

    async def turn() -> None:
        await chat_runner(ctx, book).send(text, answers, str(payload.get("page", "book")))

    await ctx.chat_jobs.start(book.id, turn)
    return chat_state(ctx, book)


@router.post("/api/books/{book_id}/chat/proposals/{proposal_id}/accept", dependencies=protected)
def accept_chat_proposal(ctx: Context, book_id: str, proposal_id: str) -> dict[str, Any]:
    """修正項目の案を、採用の修正項目にする。"""
    book = ctx.book_or_404(book_id)
    try:
        chat_runner(ctx, book).accept(proposal_id)
    except (ChatError, RevisionError) as error:
        raise HTTPException(400, str(error)) from error
    return chat_state(ctx, book)
