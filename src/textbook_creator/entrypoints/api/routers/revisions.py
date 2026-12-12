"""修正項目：一覧・1 つを見る、人が足す・直す（中身と状態）、機械の検査の取り込み。
型は schemas/revisions.py（#147）。

自動で直すか（auto_revise）は本の設定（PATCH /books/{id}/settings）で変える。
"""

import asyncio

from fastapi import APIRouter, Response

from textbook_creator.application import revisions
from textbook_creator.application.services import BookServices
from textbook_creator.domain.revisions import RevisionError
from textbook_creator.entrypoints.api.deps import Context
from textbook_creator.entrypoints.api.headers import IfMatch
from textbook_creator.entrypoints.api.jobs import accepted
from textbook_creator.entrypoints.api.pagination import (
    DEFAULT_LIMIT,
    Cursor,
    Limit,
    id_key,
    paginate,
)
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.jobs import IdempotencyKey, JobInfo
from textbook_creator.entrypoints.api.schemas.revisions import (
    Revision,
    RevisionCreate,
    RevisionPage,
    RevisionUpdate,
)
from textbook_creator.entrypoints.api.version import API_PREFIX

router = APIRouter()


def missing_revision(item_id: str) -> ApiProblem:
    return ApiProblem(404, "revision_missing", f"修正項目がありません：{item_id}")


def find_revision(services: BookServices, item_id: str) -> Revision:
    try:
        return Revision.of(revisions.revision_json(services.revisions.find(item_id)))
    except KeyError as error:
        raise missing_revision(item_id) from error


@router.get("/books/{book_id}/revisions")
def list_revisions(
    ctx: Context, book_id: str, cursor: Cursor = None, limit: Limit = DEFAULT_LIMIT
) -> RevisionPage:
    """修正項目の一覧（古い順）。数（counts）と選べるページ（pages）は、区切りによらず本の全部。"""
    view = revisions.revisions_view(ctx.services(ctx.book_or_404(book_id)))
    page, next_cursor = paginate(
        view["items"], key=lambda item: id_key(item["id"]), cursor=cursor, limit=limit
    )
    return RevisionPage.of({**view, "items": page, "next_cursor": next_cursor})


@router.post("/books/{book_id}/revisions", status_code=201)
def add_revision(
    ctx: Context, book_id: str, request: RevisionCreate, response: Response
) -> Revision:
    """画面で人が足す修正項目（はじめから採用）。知らないページ・選び方の誤りは 400。"""
    services = ctx.services(ctx.book_or_404(book_id))
    try:
        item = revisions.add_human_revision(
            services,
            request.pages,
            request.problem,
            request=request.request,
            location=request.location,
            kind=request.kind,
        )
    except RevisionError as error:
        raise ApiProblem(400, "invalid_revision", str(error)) from error
    created = Revision.of(revisions.revision_json(item))
    response.headers["Location"] = f"{API_PREFIX}/books/{book_id}/revisions/{created.id}"
    response.headers["ETag"] = created.etag
    return created


@router.get("/books/{book_id}/revisions/{item_id}")
def get_revision(ctx: Context, book_id: str, item_id: str, response: Response) -> Revision:
    found = find_revision(ctx.services(ctx.book_or_404(book_id)), item_id)
    response.headers["ETag"] = found.etag
    return found


@router.patch("/books/{book_id}/revisions/{item_id}")
def update_revision(
    ctx: Context,
    book_id: str,
    item_id: str,
    request: RevisionUpdate,
    response: Response,
    if_match: IfMatch,
) -> Revision:
    """送った項目だけを変える：ページ・場所・頼み方を書き直し、状態を移す（採用・見送り・候補に戻す。
    要確認から採用でやり直す）。全部を確かめてから 1 回で書く。

    移れない状態・書き直せない状態・知らないページは 400、印が古ければ 412。
    """
    services = ctx.services(ctx.book_or_404(book_id))
    try:
        item = revisions.update_revision(
            services,
            item_id,
            if_match,
            status=request.status,
            note=request.note,
            pages=request.pages,
            location=request.location,
            request=request.request,
        )
    except KeyError as error:
        raise missing_revision(item_id) from error
    except RevisionError as error:
        raise ApiProblem(400, "invalid_revision", str(error)) from error
    updated = Revision.of(revisions.revision_json(item))
    response.headers["ETag"] = updated.etag
    return updated


@router.post("/books/{book_id}/revisions:import-checks", status_code=202)
async def import_check_revisions(
    ctx: Context, book_id: str, response: Response, idempotency_key: IdempotencyKey = ""
) -> JobInfo:
    """機械の検査（原稿と参考文献だけで確かめられるもの）の誤りを、採用の修正項目として足す。

    前に同じ項目を作っていれば作り直さない。全章の原稿と参考文献を読むので、仕事（202）にする
    （#269）。足した数は仕事の summary に出る。
    """
    services = ctx.services(ctx.book_or_404(book_id))

    async def job() -> str:
        added = await asyncio.to_thread(revisions.import_check_candidates, services)
        if not added:
            return "機械の検査で、新しく足す誤りはありませんでした"
        return f"機械の検査の誤りを、採用の修正項目として {len(added)} 件足しました"

    started = await ctx.import_jobs.start(book_id, job, "check_import", idempotency_key or None)
    return accepted(started, book_id, response)
