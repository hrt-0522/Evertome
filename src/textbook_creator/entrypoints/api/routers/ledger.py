"""決めごと台帳。型は schemas/ledger.py（#147）。

台帳は全フェーズで 1 つ。仕上げと修正から来た候補を、人が承認・却下・書き換えする。
1 つの決めごとを変える操作（PATCH・:approve・:reject・:replace-value）は If-Match が要る。
"""

import asyncio
from collections.abc import Callable

from fastapi import APIRouter, Response

from textbook_creator.application import ledger
from textbook_creator.application.services import BookServices
from textbook_creator.domain.ledger import LedgerError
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
from textbook_creator.entrypoints.api.schemas.ledger import (
    LedgerApproval,
    LedgerBulkApproval,
    LedgerEntry,
    LedgerEntryChange,
    LedgerEntryPage,
    LedgerEntryUpdate,
    LedgerValueReplacement,
)

router = APIRouter()

ENTRY = "/books/{book_id}/ledger/entries/{entry_id}"


def missing_entry(entry_id: str) -> ApiProblem:
    return ApiProblem(404, "ledger_entry_missing", f"台帳の項目がありません：{entry_id}")


def entry_answer(services: BookServices, entry_id: str, response: Response) -> LedgerEntry:
    """今の決めごとを返し、印を ETag に入れる。"""
    try:
        entry = LedgerEntry.of(ledger.find_entry_json(services, entry_id))
    except KeyError as error:
        raise missing_entry(entry_id) from error
    response.headers["ETag"] = entry.etag
    return entry


def change_entry[T](
    services: BookServices, entry_id: str, if_match: str, operation: Callable[[], T]
) -> T:
    """印を確かめてから決めごとを変える。なければ 404、変えられなければ 400
    （印が古ければ StaleError で、problems.py が 412 にする）。"""
    try:
        with ledger.unchanged_entry(services, entry_id, if_match):
            return operation()
    except KeyError as error:
        raise missing_entry(entry_id) from error
    except LedgerError as error:
        raise ApiProblem(400, "invalid_ledger_change", str(error)) from error


@router.get("/books/{book_id}/ledger/entries")
def list_ledger_entries(
    ctx: Context, book_id: str, cursor: Cursor = None, limit: Limit = DEFAULT_LIMIT
) -> LedgerEntryPage:
    """決めごとの一覧（番号の順。却下も含む）。数（counts）は区切りによらず台帳の全部。"""
    view = ledger.ledger_view(ctx.services(ctx.book_or_404(book_id)))
    page, next_cursor = paginate(
        view["entries"], key=lambda entry: id_key(entry["id"]), cursor=cursor, limit=limit
    )
    return LedgerEntryPage.of({"items": page, "next_cursor": next_cursor, "counts": view["counts"]})


@router.get(ENTRY)
def get_ledger_entry(ctx: Context, book_id: str, entry_id: str, response: Response) -> LedgerEntry:
    return entry_answer(ctx.services(ctx.book_or_404(book_id)), entry_id, response)


@router.patch(ENTRY)
def update_ledger_entry(
    ctx: Context,
    book_id: str,
    entry_id: str,
    request: LedgerEntryUpdate,
    response: Response,
    if_match: IfMatch,
) -> LedgerEntry:
    """候補を承認する前に直す（広すぎる「使ってはいけない言い方」を削るなど）。決定は 400。"""
    services = ctx.services(ctx.book_or_404(book_id))
    change_entry(
        services,
        entry_id,
        if_match,
        lambda: services.ledger.edit(
            entry_id, subject=request.subject, value=request.value, avoid=request.avoid
        ),
    )
    return entry_answer(services, entry_id, response)


@router.post(f"{ENTRY}:approve")
def approve_ledger_entry(
    ctx: Context,
    book_id: str,
    entry_id: str,
    request: LedgerApproval,
    response: Response,
    if_match: IfMatch,
) -> LedgerEntryChange:
    """候補を決定にする。本文がその決めごとに反していれば、直す修正項目（採用）を足す。

    決定と矛盾すれば 400（replace なら、矛盾する決定を取り消して承認する）。
    """
    services = ctx.services(ctx.book_or_404(book_id))
    _, added = change_entry(
        services,
        entry_id,
        if_match,
        lambda: ledger.approve_and_import(services, entry_id, replace=request.replace),
    )
    return LedgerEntryChange(
        entry=entry_answer(services, entry_id, response), revisions_added=added
    )


@router.post(f"{ENTRY}:reject")
def reject_ledger_entry(
    ctx: Context, book_id: str, entry_id: str, response: Response, if_match: IfMatch
) -> LedgerEntry:
    """候補を却下する（同じ候補をまた足さないために残す）。"""
    services = ctx.services(ctx.book_or_404(book_id))
    change_entry(services, entry_id, if_match, lambda: services.ledger.reject(entry_id))
    return entry_answer(services, entry_id, response)


@router.post(f"{ENTRY}:replace-value")
def replace_ledger_value(
    ctx: Context,
    book_id: str,
    entry_id: str,
    request: LedgerValueReplacement,
    response: Response,
    if_match: IfMatch,
) -> LedgerEntryChange:
    """決定の値を差し替え、本文全体をそろえる修正項目（採用）を足す（#58）。候補は 400。"""
    services = ctx.services(ctx.book_or_404(book_id))
    added = change_entry(
        services,
        entry_id,
        if_match,
        lambda: ledger.replace_and_align(services, entry_id, request.value, request.avoid),
    )
    return LedgerEntryChange(
        entry=entry_answer(services, entry_id, response), revisions_added=added
    )


@router.post("/books/{book_id}/ledger:approve-all")
def approve_all_ledger_entries(ctx: Context, book_id: str) -> LedgerBulkApproval:
    """残っている候補をまとめて承認する。決定と矛盾する候補は承認せずに残し、理由をメモする。"""
    services = ctx.services(ctx.book_or_404(book_id))
    approved, held, revisions_added = ledger.approve_all_candidates(services)
    return LedgerBulkApproval(approved=approved, held=held, revisions_added=revisions_added)


@router.post("/books/{book_id}/ledger:triage", status_code=202)
async def triage_ledger(
    ctx: Context, book_id: str, response: Response, idempotency_key: IdempotencyKey = ""
) -> JobInfo:
    """候補を振り分け直す（多数派に合うものは承認し、重複・正反対は却下する）。

    候補が多いと時間がかかるので、仕事（202）にする（#269）。振り分けの報告は仕事の summary に出る。
    """
    services = ctx.services(ctx.book_or_404(book_id))

    async def job() -> str:
        report, revisions_added = await asyncio.to_thread(ledger.triage_and_import, services)
        return triage_summary(report.summary(), revisions_added)

    started = await ctx.import_jobs.start(book_id, job, "ledger_triage", idempotency_key or None)
    return accepted(started, book_id, response)


def triage_summary(report: str, revisions_added: int) -> str:
    """振り分けの報告に、本文を直すために足した修正項目の数を添える。"""
    if not revisions_added:
        return report
    return f"{report}（本文を直す修正項目を {revisions_added} 件足しました）"
