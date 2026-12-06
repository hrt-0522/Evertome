"""本の版の記録（#86）：記録の一覧と、控え（非公開の GitHub リポジトリ）の先と送ること。

控えのリポジトリは、本を作ったときに作る。作れなかった本と前からある本は、ここから作る（#100）。

控えを送るのは git の push を待つので、初めては数十秒から数分かかる（同期の関数にして、FastAPI の
スレッドで動かす）。
"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException

from textbook_creator.application import versioning
from textbook_creator.domain.versioning import BackupRepositoryError, VersioningError
from textbook_creator.entrypoints.api.deps import Context, protected

router = APIRouter()

NO_SLUG_FOR_BACKUP = (
    "先に公開用の名前（英語）を決めてください。"
    "控えのリポジトリは book-<公開用の名前> の名前で作ります"
)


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


@router.post("/api/books/{book_id}/versions/backup-repository", dependencies=protected)
def create_backup_repository(ctx: Context, book_id: str) -> dict[str, Any]:
    """book-<公開用の名前> の非公開リポジトリを GitHub に作り、控えの先にして送る（#100）。

    公開用の名前がまだなければ 400、リポジトリを作れなければ 502。
    """
    book = ctx.book_or_404(book_id)
    if not book.publish_slug:
        raise HTTPException(400, NO_SLUG_FOR_BACKUP)
    try:
        return versioning.create_backup_repository(
            ctx.services(book), ctx.backup_repositories, book.publish_slug
        )
    except BackupRepositoryError as error:
        raise HTTPException(502, f"控えのリポジトリを作れませんでした：{error}") from error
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
