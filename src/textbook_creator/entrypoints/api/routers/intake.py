"""要件定義：エージェントとの対話（裏で動かす）、要件書の下書きの書き換え、版の確定。"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException, Query, Request

from textbook_creator.application import books, partial_update, requirements_change
from textbook_creator.application.app import PLAN_GRAPH
from textbook_creator.domain.book import Book
from textbook_creator.entrypoints.api.deps import ApiContext, Context, protected

router = APIRouter()


def intake_state(ctx: ApiContext, book: Book) -> dict[str, Any]:
    state = books.intake(ctx.services(book), book.simulate).start().to_json()
    state["busy"] = ctx.intake_jobs.busy(book.id) or state.get("busy", False)
    state["error"] = ctx.intake_jobs.error(book.id)
    # 要件の変更の影響（設計書がある本で、新しい版を確定したとき。#62）
    state["change"] = requirements_change.latest_change(ctx.services(book))
    return state


@router.get("/api/books/{book_id}/intake")
def get_intake(ctx: Context, book_id: str) -> dict[str, Any]:
    return intake_state(ctx, ctx.book_or_404(book_id))


@router.post("/api/books/{book_id}/intake/answer", dependencies=protected)
async def answer(ctx: Context, book_id: str, payload: Annotated[dict[str, Any], Body()]):
    book = ctx.book_or_404(book_id)
    if ctx.intake_jobs.busy(book.id):
        raise HTTPException(409, "エージェントが考えている途中です")

    others = books.other_requirements(ctx.catalog, ctx.open_book, book)

    async def turn() -> None:
        await books.intake(ctx.services(book), book.simulate, others).answer(
            payload.get("answers", {}), payload.get("text", "")
        )

    await ctx.intake_jobs.start(book.id, turn)
    return intake_state(ctx, book)


@router.post("/api/books/{book_id}/intake/resources", dependencies=protected)
async def place_resource(
    ctx: Context, book_id: str, request: Request, name: Annotated[str, Query()]
) -> dict[str, Any]:
    """資料を置く（#71）。中身はそのまま送る（multipart にしない）。同じ名前なら置き換える。"""
    book = ctx.book_or_404(book_id)
    data = await request.body()
    try:
        books.intake(ctx.services(book), book.simulate).add_resource(name, data)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return intake_state(ctx, book)


@router.delete("/api/books/{book_id}/intake/resources/{name}", dependencies=protected)
def remove_resource(ctx: Context, book_id: str, name: str) -> dict[str, Any]:
    book = ctx.book_or_404(book_id)
    try:
        books.intake(ctx.services(book), book.simulate).remove_resource(name)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except KeyError as error:
        raise HTTPException(404, f"資料がありません：{name}") from error
    return intake_state(ctx, book)


@router.put("/api/books/{book_id}/intake/draft", dependencies=protected)
def edit_draft(ctx: Context, book_id: str, draft: Annotated[dict[str, Any], Body()]):
    book = ctx.book_or_404(book_id)
    books.intake(ctx.services(book), book.simulate).edit_draft(draft)
    return intake_state(ctx, book)


@router.post("/api/books/{book_id}/intake/commit", dependencies=protected)
async def commit(ctx: Context, book_id: str):
    """要件書の版を確定する。

    設計書がまだなければ、計画の新しい実行を始める（ここで制御がグラフに移る）。
    設計書があれば、計画には戻らず、影響の見積もりを裏で動かす。人が選ぶまで待つ（#62）。
    """
    book = ctx.book_or_404(book_id)
    if ctx.intake_jobs.busy(book.id):
        raise HTTPException(409, "エージェントが考えている途中です")
    services = ctx.services(book)
    try:
        version = books.commit_requirements(services, book.simulate)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    if requirements_change.needs_assessment(services):
        await start_assessment(ctx, book)
        return {"version": version, "status": ctx.supervisor.status(book).to_json()}
    status = ctx.supervisor.start(book, fresh=True, graph=PLAN_GRAPH)
    return {"version": version, "status": status.to_json()}


async def start_assessment(ctx: ApiContext, book: Book) -> None:
    """影響の見積もりを裏で動かす（要件定義の対話と同じ表で、考え中を出す）。"""

    async def assess() -> None:
        await requirements_change.assess(ctx.services(book), book.simulate)

    await ctx.intake_jobs.start(book.id, assess)


@router.post("/api/books/{book_id}/intake/change/assess", dependencies=protected)
async def assess_again(ctx: Context, book_id: str) -> dict[str, Any]:
    """見積もりに失敗したとき、もう一度見積もる。"""
    book = ctx.book_or_404(book_id)
    if ctx.intake_jobs.busy(book.id):
        raise HTTPException(409, "エージェントが考えている途中です")
    change = requirements_change.latest_change(ctx.services(book))
    if change is None or change.get("decision"):
        raise HTTPException(400, "見積もり直す要件の変更がありません")
    await start_assessment(ctx, book)
    return intake_state(ctx, book)


@router.post("/api/books/{book_id}/intake/change/decide", dependencies=protected)
async def decide(ctx: Context, book_id: str, payload: Annotated[dict[str, Any], Body()]):
    """人の選択。計画からやり直すなら、計画の新しい実行を始める。"""
    book = ctx.book_or_404(book_id)
    if ctx.intake_jobs.busy(book.id):
        raise HTTPException(409, "見積もっている途中です")
    services = ctx.services(book)
    try:
        change = requirements_change.decide(services, str(payload.get("decision", "")))
    except requirements_change.ChangeError as error:
        raise HTTPException(400, str(error)) from error
    if change["decision"] == "whole":
        status = ctx.supervisor.start(book, fresh=True, graph=PLAN_GRAPH)
        return {"change": change, "status": status.to_json()}

    # 一部を直す：裏で設計書の該当部分を直し、終わったら本の状態から決まるフェーズを始める
    # （足した章があれば実行、なければ修正。計画は通らない。#64）
    async def update() -> None:
        await partial_update.update(ctx.services(book), book.simulate)
        ctx.supervisor.start(book, fresh=True)

    await ctx.intake_jobs.start(book.id, update)
    return {"change": change, "status": ctx.supervisor.status(book).to_json()}
