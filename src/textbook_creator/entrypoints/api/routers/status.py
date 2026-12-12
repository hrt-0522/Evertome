"""本をまたいだ状態（#379）：本ごとに、今どこで何を待っているか。控えと公開の状態も並べる（#101）。

読むだけ。型は schemas/status.py。"""

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Query

from textbook_creator.application import status
from textbook_creator.application.status import WaitKind
from textbook_creator.delivery.domain.deployments import Deployment, current_deployment
from textbook_creator.delivery.domain.publishing import TARGET_LABELS, PublishTarget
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


def publish_facts(
    history: list[Deployment], slug: str, records_since: Callable[[str], int | None]
) -> list[dict[str, Any]]:
    """公開の先ごとに、今出ている本のバージョンと、そのあとに直した記録の数（#101）。

    生成（本の記録）と配布（配布の記録）の両方を読むので、両方を知る入口に置く（ADR 0062）。
    history は配布の記録（古い順、全部の本）。slug が空なら出していない。
    records_since は本のバージョンより新しい記録の数（記録にない版なら None）。
    """
    facts = []
    for target in PublishTarget:
        current = current_deployment(history, target, slug) if slug else None
        facts.append(
            {
                "target": target.value,
                "label": TARGET_LABELS[target],
                "deployed_at": current.finished_at if current else None,
                "book_version": current.book_version if current else None,
                "changes_since": records_since(current.book_version) if current else None,
            }
        )
    return facts


def book_row(ctx: ApiContext, book: Book, history: list[Deployment]) -> dict[str, Any]:
    summary = summary_data(ctx, book)
    services = ctx.services(book)
    row = status.book_status(summary, status.intake_facts(services), running_detail(book, summary))
    versioning = services.versioning  # git は数えるだけで、差分は計算しない
    return {
        **row,
        "publish_slug": book.publish_slug or None,
        "backup": status.backup_facts(versioning.backup_status()),
        "publish": publish_facts(history, book.publish_slug, versioning.records_since),
    }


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
    history = ctx.delivery.deployments.history()  # 配布の記録は全部の本で 1 回だけ読む
    rows = [book_row(ctx, book, history) for book in ordered]
    return StatusBoard.of(status.board(rows, wait))
