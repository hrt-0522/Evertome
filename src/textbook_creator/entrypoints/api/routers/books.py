"""本：一覧と新しい本、Start・Restart・Stop、書き出した本（site/）、成果物、サーバーの状態。"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import FileResponse

from textbook_creator.application import books
from textbook_creator.domain.book import Book
from textbook_creator.entrypoints.api.deps import ApiContext, Context, protected

router = APIRouter()


def summary(ctx: ApiContext, book: Book) -> dict[str, Any]:
    data = books.book_summary(ctx.services(book), book)
    try:
        data["status"] = ctx.supervisor.status(book).to_json()
    except Exception as error:  # 一覧は、壊れた本があっても出す
        data["error"] = str(error)
    return data


@router.get("/api/health")
def health(ctx: Context) -> dict[str, Any]:
    return {"ok": True, "books_dir": str(ctx.catalog.books_dir)}


@router.get("/api/token")
def token(ctx: Context) -> dict[str, str]:
    """画面の開発用サーバー（Vite）のときに使う。ほかのサイトからは、
    ブラウザの同一オリジンの決まりで、この答えを読めない。"""
    return {"token": ctx.guard.token}


@router.get("/api/books")
def list_books(ctx: Context) -> list[dict[str, Any]]:
    return [summary(ctx, book) for book in ctx.catalog.books()]


@router.post("/api/books", dependencies=protected)
def create_book(
    ctx: Context, name: Annotated[str, Body()], simulate: Annotated[bool, Body()] = False
) -> dict[str, Any]:
    try:
        book = ctx.catalog.create(name, simulate)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except FileExistsError as error:
        raise HTTPException(409, str(error)) from error
    return summary(ctx, book)


@router.get("/api/books/{book_id}")
def book_detail(ctx: Context, book_id: str) -> dict[str, Any]:
    return summary(ctx, ctx.book_or_404(book_id))


@router.post("/api/books/{book_id}/start", dependencies=protected)
def start(ctx: Context, book_id: str, fresh: Annotated[bool, Body(embed=True)] = False):
    return ctx.supervisor.start(ctx.book_or_404(book_id), fresh=fresh).to_json()


@router.post("/api/books/{book_id}/restart", dependencies=protected)
def restart(ctx: Context, book_id: str):
    """道具を更新したあと、動いているループを新しいコードで続きから動かす。"""
    return ctx.supervisor.restart(ctx.book_or_404(book_id)).to_json()


@router.post("/api/books/{book_id}/stop", dependencies=protected)
def stop(ctx: Context, book_id: str):
    return ctx.supervisor.stop(ctx.book_or_404(book_id)).to_json()


@router.get("/books/{book_id}/site/{file_path:path}", include_in_schema=False)
def book_site(ctx: Context, book_id: str, file_path: str) -> FileResponse:
    """書き出した本（site/）を開く。本のフォルダの site/ の外は見せない。"""
    site_dir = ctx.book_or_404(book_id).paths.site_dir.resolve()
    target = (site_dir / (file_path or "index.html")).resolve()
    if target.is_dir():
        target = target / "index.html"
    if not target.is_relative_to(site_dir) or not target.is_file():
        raise HTTPException(404, "ありません")
    return FileResponse(target, headers={"Cache-Control": "no-store"})


@router.get("/api/books/{book_id}/documents")
def documents(ctx: Context, book_id: str) -> list[dict[str, Any]]:
    return books.plan_documents(ctx.services(ctx.book_or_404(book_id)))
