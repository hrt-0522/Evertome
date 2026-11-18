"""決めごと台帳。

台帳は全フェーズで 1 つ。仕上げと修正から来た候補を、人が承認・却下・書き換えする。
"""

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException

from textbook_creator.application import ledger
from textbook_creator.application.services import BookServices
from textbook_creator.domain.ledger import LedgerError
from textbook_creator.entrypoints.api.deps import Context, protected

router = APIRouter()


def ledger_or_error(services: BookServices, operation: Callable[[], object]) -> dict[str, Any]:
    try:
        operation()
    except KeyError as error:
        raise HTTPException(404, f"台帳の項目がありません：{error}") from error
    except LedgerError as error:
        raise HTTPException(400, str(error)) from error
    return ledger.ledger_view(services)


@router.get("/api/books/{book_id}/ledger")
def get_ledger(ctx: Context, book_id: str) -> dict[str, Any]:
    return ledger.ledger_view(ctx.services(ctx.book_or_404(book_id)))


@router.post("/api/books/{book_id}/ledger/{entry_id}/approve", dependencies=protected)
def approve_ledger_entry(
    ctx: Context, book_id: str, entry_id: str, replace: bool = False
) -> dict[str, Any]:
    """承認したら、本文がその決めごとに反していれば、直す修正項目（採用）を足す。

    replace なら、矛盾する決定を取り消して（却下にして）承認する。
    """
    services = ctx.services(ctx.book_or_404(book_id))
    return ledger_or_error(
        services, lambda: ledger.approve_and_import(services, entry_id, replace=replace)
    )


@router.post("/api/books/{book_id}/ledger/approve-all", dependencies=protected)
def approve_all_ledger_entries(ctx: Context, book_id: str) -> dict[str, Any]:
    """残っている候補をまとめて承認する。決定と矛盾する候補は承認せずに残し、理由をメモする。"""
    services = ctx.services(ctx.book_or_404(book_id))
    approved, held, revisions_added = ledger.approve_all_candidates(services)
    return {
        **ledger.ledger_view(services),
        "approved": approved,
        "held": held,
        "revisions_added": revisions_added,
    }


@router.post("/api/books/{book_id}/ledger/triage", dependencies=protected)
def triage_ledger(ctx: Context, book_id: str) -> dict[str, Any]:
    """候補を振り分け直す（多数派に合うものは承認し、重複・正反対は却下する）。"""
    services = ctx.services(ctx.book_or_404(book_id))
    report, revisions_added = ledger.triage_and_import(services)
    return {
        **ledger.ledger_view(services),
        "summary": report.summary(),
        "revisions_added": revisions_added,
    }


@router.put("/api/books/{book_id}/ledger/{entry_id}/replace", dependencies=protected)
def replace_ledger_value(
    ctx: Context, book_id: str, entry_id: str, payload: Annotated[dict[str, Any], Body()]
) -> dict[str, Any]:
    """決定の値を差し替え、本文全体をそろえる修正項目（採用）を足す（#58）。"""
    services = ctx.services(ctx.book_or_404(book_id))
    avoid = payload.get("avoid")
    try:
        added = ledger.replace_and_align(
            services,
            entry_id,
            str(payload.get("value", "")),
            [str(phrase) for phrase in avoid] if avoid is not None else None,
        )
    except KeyError as error:
        raise HTTPException(404, f"台帳の項目がありません：{error}") from error
    except LedgerError as error:
        raise HTTPException(400, str(error)) from error
    return {**ledger.ledger_view(services), "revisions_added": added}


@router.post("/api/books/{book_id}/ledger/{entry_id}/reject", dependencies=protected)
def reject_ledger_entry(ctx: Context, book_id: str, entry_id: str) -> dict[str, Any]:
    services = ctx.services(ctx.book_or_404(book_id))
    return ledger_or_error(services, lambda: services.ledger.reject(entry_id))


@router.put("/api/books/{book_id}/ledger/{entry_id}", dependencies=protected)
def edit_ledger_entry(
    ctx: Context, book_id: str, entry_id: str, payload: Annotated[dict[str, Any], Body()]
) -> dict[str, Any]:
    services = ctx.services(ctx.book_or_404(book_id))
    avoid = payload.get("avoid")
    return ledger_or_error(
        services,
        lambda: services.ledger.edit(
            entry_id,
            subject=payload.get("subject"),
            value=payload.get("value"),
            avoid=[str(phrase) for phrase in avoid] if avoid is not None else None,
        ),
    )
