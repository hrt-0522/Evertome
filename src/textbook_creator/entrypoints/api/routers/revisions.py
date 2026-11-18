"""修正項目：一覧、人が足す・状態を変える・書き換える、自動で直すかの切り替え、機械の検査の取り込み。"""

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException

from textbook_creator.application import revisions
from textbook_creator.application.services import BookServices
from textbook_creator.domain.revisions import RevisionError
from textbook_creator.entrypoints.api.deps import Context, protected

router = APIRouter()


def revision_or_error(services: BookServices, operation: Callable[[], object]) -> dict[str, Any]:
    try:
        operation()
    except KeyError as error:
        raise HTTPException(404, f"修正項目がありません：{error}") from error
    except RevisionError as error:
        raise HTTPException(400, str(error)) from error
    return revisions.revisions_view(services)


@router.get("/api/books/{book_id}/revisions")
def get_revisions(ctx: Context, book_id: str) -> dict[str, Any]:
    return revisions.revisions_view(ctx.services(ctx.book_or_404(book_id)))


@router.post("/api/books/{book_id}/revisions", dependencies=protected)
def add_revision(ctx: Context, book_id: str, payload: Annotated[dict[str, Any], Body()]):
    """画面で人が足す修正項目（はじめから採用）。"""
    services = ctx.services(ctx.book_or_404(book_id))
    return revision_or_error(
        services,
        lambda: revisions.add_human_revision(
            services,
            [str(page) for page in payload.get("pages") or []],
            str(payload.get("problem", "")),
            request=str(payload.get("request", "")),
            location=str(payload.get("location", "")),
            kind="rewrite" if payload.get("kind") == "rewrite" else "fix",
        ),
    )


@router.post("/api/books/{book_id}/revisions/{item_id}/status", dependencies=protected)
def set_revision_status(
    ctx: Context, book_id: str, item_id: str, payload: Annotated[dict[str, Any], Body()]
):
    services = ctx.services(ctx.book_or_404(book_id))
    return revision_or_error(
        services,
        lambda: services.revisions.set_status(
            item_id, str(payload.get("status", "")), str(payload.get("note", ""))
        ),
    )


@router.put("/api/books/{book_id}/revisions/{item_id}", dependencies=protected)
def edit_revision(
    ctx: Context, book_id: str, item_id: str, payload: Annotated[dict[str, Any], Body()]
):
    services = ctx.services(ctx.book_or_404(book_id))
    pages = payload.get("pages")
    return revision_or_error(
        services,
        lambda: revisions.edit_revision(
            services,
            item_id,
            pages=[str(page) for page in pages] if pages is not None else None,
            location=payload.get("location"),
            request=payload.get("request"),
        ),
    )


@router.post("/api/books/{book_id}/revisions/auto", dependencies=protected)
def set_auto_revise(ctx: Context, book_id: str, enabled: Annotated[bool, Body(embed=True)]):
    """採用した修正項目を、見回りが自動で直すか（book.json の auto_revise）。"""
    services = ctx.services(ctx.book_or_404(book_id))
    revisions.set_auto_revise(services, enabled)
    return revisions.revisions_view(services)


@router.post("/api/books/{book_id}/revisions/import-checks", dependencies=protected)
def import_checks(ctx: Context, book_id: str) -> dict[str, Any]:
    """機械の検査（原稿と参考文献だけで確かめられるもの）の誤りを、採用の修正項目として足す。"""
    services = ctx.services(ctx.book_or_404(book_id))
    added = revisions.import_check_candidates(services)
    return {"added": len(added), **revisions.revisions_view(services)}
