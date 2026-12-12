"""右のチャット欄。型は schemas/chat.py（#147）。

使い方の説明役。「修正」のページでは修正の聞き取り役も兼ね、修正項目の案を返す（docs/design/chat.md）。
"""

from fastapi import APIRouter, Response

from textbook_creator.application.chat.turn import (
    ChatError,
    ChatTurnRunner,
    ProposalAlreadyAcceptedError,
    ProposalMissingError,
)
from textbook_creator.domain.book import Book
from textbook_creator.domain.revisions import RevisionError
from textbook_creator.entrypoints.api.deps import ApiContext, Context
from textbook_creator.entrypoints.api.jobs import accepted
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.chat import ChatMessageCreate, ChatState
from textbook_creator.entrypoints.api.schemas.jobs import IdempotencyKey, JobInfo

router = APIRouter()


def chat_runner(ctx: ApiContext, book: Book) -> ChatTurnRunner:
    return ChatTurnRunner(ctx.services(book), simulate=book.simulate)


def chat_state(ctx: ApiContext, book: Book) -> ChatState:
    state = chat_runner(ctx, book).state()
    state["busy"] = ctx.chat_jobs.busy(book.id) or state["busy"]
    state["error"] = ctx.chat_jobs.error(book.id)
    return ChatState.of(state)


@router.get("/books/{book_id}/chat")
def get_chat(ctx: Context, book_id: str) -> ChatState:
    """会話と、考えている途中か。"""
    return chat_state(ctx, ctx.book_or_404(book_id))


@router.post("/books/{book_id}/chat/messages", status_code=202)
async def send_chat_message(
    ctx: Context,
    book_id: str,
    request: ChatMessageCreate,
    response: Response,
    idempotency_key: IdempotencyKey = "",
) -> JobInfo:
    """発言（または聞き返しへの答え）を送り、エージェントのターンを仕事として裏で始める（202 と
    Location。#269）。答えは GET /chat で読む。考えている途中なら 409。"""
    book = ctx.book_or_404(book_id)

    async def turn() -> None:
        await chat_runner(ctx, book).send(request.text.strip(), request.answers, request.page)

    started = await ctx.chat_jobs.start(book.id, turn, "chat_turn", idempotency_key or None)
    return accepted(started, book.id, response)


@router.post("/books/{book_id}/chat/proposals/{proposal_id}:accept")
def accept_chat_proposal(ctx: Context, book_id: str, proposal_id: str) -> ChatState:
    """修正項目の案を、採用の修正項目にする（やり直し・見送りの案は、今ある修正項目を変える）。

    案がなければ 404、もう押してあれば 409、案のとおりにできなければ 400。
    """
    book = ctx.book_or_404(book_id)
    try:
        chat_runner(ctx, book).accept(proposal_id)
    except ProposalMissingError as error:
        raise ApiProblem(404, "proposal_missing", str(error)) from error
    except ProposalAlreadyAcceptedError as error:
        raise ApiProblem(409, "proposal_accepted", str(error)) from error
    except (ChatError, RevisionError) as error:
        raise ApiProblem(400, "invalid_proposal", str(error)) from error
    return chat_state(ctx, book)
