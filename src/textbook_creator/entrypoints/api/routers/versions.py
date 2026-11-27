"""本の版の記録（#86）：記録の一覧と、控え（非公開の GitHub リポジトリ）の先と送ること。

控えを送るのは git の push を待つので、初めては数十秒から数分かかる（同期の関数にして、FastAPI の
スレッドで動かす）。
"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException

from textbook_creator.application import versioning
from textbook_creator.domain.versioning import VersioningError
from textbook_creator.entrypoints.api.deps import Context, protected

router = APIRouter()


@router.get("/api/books/{book_id}/versions")
def versions(ctx: Context, book_id: str) -> dict[str, Any]:
    """新しい順の記録（50 件まで）と、控えの状態。"""
    book = ctx.book_or_404(book_id)
    try:
        return versioning.history_view(ctx.services(book))
    except VersioningError as error:
        raise HTTPException(502, f"版の記録を読めませんでした：{error}") from error


@router.post("/api/books/{book_id}/versions/backup", dependencies=protected)
def set_backup(
    ctx: Context, book_id: str, remote_url: Annotated[str, Body(embed=True)]
) -> dict[str, Any]:
    """控えを送る先（空なら送らない）。決めたらすぐ送る。URL が規則に合わなければ 400。"""
    book = ctx.book_or_404(book_id)
    try:
        return versioning.set_backup_remote(ctx.services(book), remote_url)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except VersioningError as error:
        raise HTTPException(502, f"控えの先を決められませんでした：{error}") from error


@router.post("/api/books/{book_id}/versions/push", dependencies=protected)
def push(ctx: Context, book_id: str) -> dict[str, Any]:
    """まだ送っていない記録を控えに送る（失敗は控えの状態に出る）。"""
    book = ctx.book_or_404(book_id)
    try:
        return versioning.push_backup(ctx.services(book))
    except VersioningError as error:
        raise HTTPException(502, f"控えに送れませんでした：{error}") from error
