"""本をまたいだ状態（#379）：本ごとに、今どこで何を待っているか。

読むだけ。型は schemas/status.py。"""

from typing import Annotated, Any

from fastapi import APIRouter, Query

from textbook_creator.application import status
from textbook_creator.application.status import WaitKind
from textbook_creator.domain.book import Book
from textbook_creator.entrypoints.api.deps import ApiContext, Context
from textbook_creator.entrypoints.api.routers.books import summary_data
from textbook_creator.entrypoints.api.schemas.status import StatusBoard
from textbook_creator.workflow.runtime.reader import UnknownRunError, shared_reader

router = APIRouter()


def running_detail(book: Book, summary: dict[str, Any]) -> dict[str, Any] | None:
    """動いている実行の様子（今のノードを読むため）。動いていなければ None。"""
    loop = summary.get("status") or {}
    latest = loop.get("latest_run") or {}
    if not loop.get("alive") or not latest.get("run_id"):
        return None
    try:
        return shared_reader(book.paths.runs_dir).detail(latest["run_id"])
    except (UnknownRunError, OSError, ValueError):
        return None


def book_row(ctx: ApiContext, book: Book) -> dict[str, Any]:
    summary = summary_data(ctx, book)
    services = ctx.services(book)
    return status.book_status(summary, status.intake_facts(services), running_detail(book, summary))


@router.get("/status")
def get_status(
    ctx: Context,
    wait: Annotated[
        WaitKind | None, Query(description="待ちの種類で絞る（利用枠・あなたの番・素材）")
    ] = None,
) -> StatusBoard:
    """全部の本の状態（新しく作った順）。あなたの番の数は全部の本で数える。"""
    ordered = sorted(
        ctx.catalog.books(), key=lambda book: f"{book.created_at}\x00{book.id}", reverse=True
    )
    rows = [book_row(ctx, book) for book in ordered]
    return StatusBoard.of(status.board(rows, wait))
