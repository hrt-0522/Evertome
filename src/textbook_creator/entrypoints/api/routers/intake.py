"""要件定義：エージェントとの対話（裏で動かす）、下書きの書き換え、資料、確定、変更の見積もりと選択。
確定した要件書のバージョンを読む。型は schemas/intake.py（#145）。"""

from typing import Annotated

from fastapi import APIRouter, Body, Path, Request, Response

from textbook_creator.application import (
    books,
    partial_update,
    requirements_change,
    requirements_documents,
)
from textbook_creator.application.app import PLAN_GRAPH
from textbook_creator.application.supervisor import BookStatus
from textbook_creator.domain.book import Book
from textbook_creator.entrypoints.api.deps import ApiContext, Context, protected
from textbook_creator.entrypoints.api.headers import IfMatch
from textbook_creator.entrypoints.api.pagination import DEFAULT_LIMIT, Cursor, Limit, paginate
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.books import LoopStatus
from textbook_creator.entrypoints.api.schemas.intake import (
    BookRequirements,
    BookRequirementsPage,
    ChangeDecided,
    ChangeDecisionRequest,
    CommittedRequirements,
    IntakeState,
    IntakeTurn,
    RequirementsChange,
    RequirementsDocument,
    RequirementsVersionContent,
    RequirementsVersionInfo,
    RequirementsVersionPage,
)
from textbook_creator.entrypoints.api.schemas.jobs import IdempotencyKey, JobInfo

router = APIRouter()

THINKING = "エージェントが考えている途中です"
# 資料の名前：パスの区切りや制御文字を含まない、ファイルの名前
RESOURCE_NAME = Annotated[
    str, Path(pattern=r"^[^/\\\x00-\x1f\x7f]+$", max_length=255, description="資料の名前")
]


def intake_state(ctx: ApiContext, book: Book, response: Response | None = None) -> IntakeState:
    services = ctx.services(book)
    state = requirements_documents.intake_state(services, book.simulate)
    state["busy"] = ctx.intake_jobs.busy(book.id) or state.get("busy", False)
    state["error"] = ctx.intake_jobs.error(book.id)
    # 要件の変更の影響（設計書がある本で、新しいバージョンを確定したとき。#62）
    state["change"] = requirements_change.latest_change(services)
    if response is not None:
        response.headers["ETag"] = state["draft_etag"]
    return IntakeState.of(state)


def refuse_while_thinking(ctx: ApiContext, book: Book) -> None:
    if ctx.intake_jobs.busy(book.id):
        raise ApiProblem(409, "job_busy", THINKING)


def loop_status(ctx: ApiContext, book: Book, status: BookStatus | None = None) -> LoopStatus:
    return LoopStatus.of((status or ctx.supervisor.status(book)).to_json())


@router.get("/books/{book_id}/intake")
def get_intake(ctx: Context, book_id: str, response: Response) -> IntakeState:
    """要件定義の今の状態。ETag は下書きの印。"""
    return intake_state(ctx, ctx.book_or_404(book_id), response)


def accepted(job: JobInfo, response: Response) -> JobInfo:
    """受け付けた仕事を返す（202 と Location: /api/v1/jobs/{id}）。"""
    response.headers["Location"] = job.location
    return job


@router.post("/books/{book_id}/intake/turns", dependencies=protected, status_code=202)
async def answer(
    ctx: Context,
    book_id: str,
    turn: IntakeTurn,
    response: Response,
    idempotency_key: IdempotencyKey = "",
) -> JobInfo:
    """人の番を送り、エージェントの次のターンを仕事として裏で始める（終わりは仕事で見る）。"""
    book = ctx.book_or_404(book_id)
    others = books.other_requirements(ctx.catalog, ctx.open_book, book)

    async def run_turn() -> None:
        await books.intake(ctx.services(book), book.simulate, others).answer(
            turn.answers, turn.text
        )

    job = await ctx.intake_jobs.start(book.id, run_turn, "intake_turn", idempotency_key or None)
    return accepted(JobInfo.of_job(job, book.id), response)


@router.put(
    "/books/{book_id}/intake/resources/{name}",
    dependencies=protected,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
            },
        }
    },
)
async def place_resource(
    ctx: Context, book_id: str, name: RESOURCE_NAME, request: Request
) -> IntakeState:
    """資料を置く（#71）。中身はそのまま送る（multipart にしない）。同じ名前なら置き換える。"""
    book = ctx.book_or_404(book_id)
    data = await request.body()
    try:
        books.intake(ctx.services(book), book.simulate).add_resource(name, data)
    except ValueError as error:
        raise ApiProblem(400, "invalid_resource", str(error)) from error
    return intake_state(ctx, book)


@router.delete("/books/{book_id}/intake/resources/{name}", dependencies=protected)
def remove_resource(ctx: Context, book_id: str, name: RESOURCE_NAME) -> IntakeState:
    book = ctx.book_or_404(book_id)
    try:
        books.intake(ctx.services(book), book.simulate).remove_resource(name)
    except ValueError as error:
        raise ApiProblem(400, "invalid_resource", str(error)) from error
    except KeyError as error:
        raise ApiProblem(404, "resource_missing", f"資料がありません：{name}") from error
    return intake_state(ctx, book)


@router.put("/books/{book_id}/intake/draft", dependencies=protected)
def edit_draft(
    ctx: Context,
    book_id: str,
    draft: Annotated[RequirementsDocument, Body()],
    if_match: IfMatch,
    response: Response,
) -> IntakeState:
    """人が下書きを直す。分野の要件書の形にない項目は捨てる。"""
    book = ctx.book_or_404(book_id)
    requirements_documents.edit_draft(
        ctx.services(book), book.simulate, if_match, draft.model_dump()
    )
    return intake_state(ctx, book, response)


@router.post("/books/{book_id}/intake:commit", dependencies=protected)
async def commit(ctx: Context, book_id: str, if_match: IfMatch) -> CommittedRequirements:
    """読んだときの下書きを、要件書の新しいバージョンとして確定する。

    設計書がまだなければ、計画の新しい実行を始める（ここで制御がグラフに移る）。
    設計書があれば、計画には戻らず、影響の見積もりを裏で動かす。人が選ぶまで待つ（#62）。
    """
    book = ctx.book_or_404(book_id)
    refuse_while_thinking(ctx, book)
    services = ctx.services(book)
    try:
        version = requirements_documents.commit(services, book.simulate, if_match)
    except ValueError as error:
        raise ApiProblem(409, "requirements_incomplete", str(error)) from error
    info = RequirementsVersionInfo(number=version["number"], committed_at=version["committed_at"])
    if requirements_change.needs_assessment(services):
        job = await start_assessment(ctx, book)
        return CommittedRequirements(version=info, status=loop_status(ctx, book), job=job)
    status = ctx.supervisor.start(book, fresh=True, graph=PLAN_GRAPH)
    return CommittedRequirements(version=info, status=loop_status(ctx, book, status), job=None)


async def start_assessment(
    ctx: ApiContext, book: Book, idempotency_key: str | None = None
) -> JobInfo:
    """影響の見積もりを仕事として裏で動かす（要件定義と同じ列に並べ、考え中を出す）。"""

    async def assess() -> None:
        await requirements_change.assess(ctx.services(book), book.simulate)

    job = await ctx.intake_jobs.start(book.id, assess, "requirements_assessment", idempotency_key)
    return JobInfo.of_job(job, book.id)


@router.post("/books/{book_id}/intake/change:assess", dependencies=protected, status_code=202)
async def assess_again(
    ctx: Context, book_id: str, response: Response, idempotency_key: IdempotencyKey = ""
) -> JobInfo:
    """見積もりに失敗したとき、もう一度見積もる（仕事を返す）。"""
    book = ctx.book_or_404(book_id)
    refuse_while_thinking(ctx, book)
    change = requirements_change.latest_change(ctx.services(book))
    if change is None or change.get("decision"):
        raise ApiProblem(409, "no_change_to_assess", "見積もり直す要件の変更がありません")
    return accepted(await start_assessment(ctx, book, idempotency_key or None), response)


@router.post("/books/{book_id}/intake/change:decide", dependencies=protected)
async def decide(ctx: Context, book_id: str, request: ChangeDecisionRequest) -> ChangeDecided:
    """人の選択。計画からやり直すなら、計画の新しい実行を始める。"""
    book = ctx.book_or_404(book_id)
    if ctx.intake_jobs.busy(book.id):
        raise ApiProblem(409, "job_busy", "見積もっている途中です")
    services = ctx.services(book)
    try:
        change = requirements_change.decide(services, request.decision)
    except requirements_change.ChangeError as error:
        raise ApiProblem(409, "change_not_decidable", str(error)) from error
    if change["decision"] == "whole":
        status = ctx.supervisor.start(book, fresh=True, graph=PLAN_GRAPH)
        return ChangeDecided(
            change=RequirementsChange.of(change), status=loop_status(ctx, book, status), job=None
        )

    # 一部を直す：裏で設計書の該当部分を直し、終わったら本の状態から決まるフェーズを始める
    # （足した章があれば実行、なければ修正。計画は通らない。#64）
    async def update() -> None:
        await partial_update.update(ctx.services(book), book.simulate)
        ctx.supervisor.start(book, fresh=True)

    job = await ctx.intake_jobs.start(book.id, update, "requirements_update")
    return ChangeDecided(
        change=RequirementsChange.of(change),
        status=loop_status(ctx, book),
        job=JobInfo.of_job(job, book.id),
    )


@router.get("/books/{book_id}/requirements")
def list_requirements_versions(
    ctx: Context, book_id: str, cursor: Cursor = None, limit: Limit = DEFAULT_LIMIT
) -> RequirementsVersionPage:
    """確定した要件書のバージョン（新しい順）。"""
    book = ctx.book_or_404(book_id)
    versions = list(reversed(requirements_documents.version_list(ctx.services(book))))
    page, next_cursor = paginate(
        versions,
        key=lambda version: f"{version['number']:08d}",
        cursor=cursor,
        limit=limit,
        descending=True,
    )
    return RequirementsVersionPage(
        items=[RequirementsVersionInfo.of(version) for version in page], next_cursor=next_cursor
    )


@router.get("/books/{book_id}/requirements/{number}")
def get_requirements_version(
    ctx: Context, book_id: str, number: Annotated[int, Path(ge=1)]
) -> RequirementsVersionContent:
    book = ctx.book_or_404(book_id)
    try:
        content = requirements_documents.version_content(ctx.services(book), number)
    except requirements_documents.VersionMissingError as error:
        raise ApiProblem(
            404, "requirements_version_missing", f"要件書のバージョン {number} はありません"
        ) from error
    return RequirementsVersionContent.of(content)


@router.get("/requirements")
def list_book_requirements(
    ctx: Context, cursor: Cursor = None, limit: Limit = DEFAULT_LIMIT
) -> BookRequirementsPage:
    """確定した要件書がある本ごとの、いちばん新しいバージョン（作り物の本は除く）。"""
    created = {book.id: book.created_at for book in ctx.catalog.books()}

    def newest_first(entry: dict) -> str:
        return f"{created.get(entry['book_id'], '')}\x00{entry['book_id']}"

    found = sorted(
        requirements_documents.latest_of_every_book(ctx.catalog, ctx.open_book),
        key=newest_first,
        reverse=True,
    )
    page, next_cursor = paginate(
        found,
        key=newest_first,
        cursor=cursor,
        limit=limit,
        descending=True,
    )
    return BookRequirementsPage(
        items=[BookRequirements.of(entry) for entry in page], next_cursor=next_cursor
    )
