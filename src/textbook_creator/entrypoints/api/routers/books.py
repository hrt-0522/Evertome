"""本：一覧と新しい本、本を消す、Start・Restart・Stop、書き出した本（site/）、成果物、サーバーの状態。"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from textbook_creator.application import book_ids, books
from textbook_creator.application.new_book import create_book as create_new_book
from textbook_creator.application.publishing import SlugTakenError
from textbook_creator.application.supervisor import (
    CHAT_THINKING,
    INTAKE_THINKING,
    BookBusyError,
    BookMissingError,
)
from textbook_creator.domain.book import Book
from textbook_creator.entrypoints.api.deps import (
    RESTART_SERVER,
    ApiContext,
    Context,
    protected,
)
from textbook_creator.entrypoints.api.problems import ApiProblem

router = APIRouter()


def summary(ctx: ApiContext, book: Book) -> dict[str, Any]:
    data = books.book_summary(ctx.services(book), book)
    try:
        data["status"] = ctx.supervisor.status(book).to_json()
    except Exception as error:  # 一覧は、壊れた本があっても出す
        data["error"] = str(error)
    return data


@router.get("/health")
def health(ctx: Context) -> dict[str, Any]:
    """サーバーの様子。code_outdated なら、画面の上に起こし直すコマンドを出す。"""
    return {
        "ok": True,
        "books_dir": str(ctx.catalog.books_dir),
        "started_at": ctx.started_at,
        "code_outdated": ctx.code_outdated(),
        "restart_command": RESTART_SERVER,
    }


@router.get("/token")
def token(ctx: Context) -> dict[str, str]:
    """画面の開発用サーバー（Vite）のときに使う。ほかのサイトからは、
    ブラウザの同一オリジンの決まりで、この答えを読めない。"""
    return {"token": ctx.guard.token}


@router.get("/books")
def list_books(ctx: Context) -> list[dict[str, Any]]:
    return [summary(ctx, book) for book in ctx.catalog.books()]


@router.post("/books", dependencies=protected)
def create_book(
    ctx: Context,
    name: Annotated[str, Body()],
    simulate: Annotated[bool, Body()] = False,
    slug: Annotated[str, Body()] = "",
) -> dict[str, Any]:
    """新しい本。slug は公開用の名前（英語）で、控えのリポジトリ book-<slug> も作る（#100）。

    控えのリポジトリを作れなくても本は作り、backup_error に理由を入れて返す。
    """
    try:
        created = create_new_book(
            ctx.catalog, ctx.open_book, ctx.backup_repositories, name, slug, simulate
        )
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except (FileExistsError, SlugTakenError) as error:
        raise HTTPException(409, str(error)) from error
    return {**summary(ctx, created.book), "backup_error": created.backup_error}


@router.get("/books/{book_id}")
def book_detail(ctx: Context, book_id: str) -> dict[str, Any]:
    return summary(ctx, ctx.book_or_404(book_id))


@router.post("/books/{book_id}/name", dependencies=protected)
def rename_book(
    ctx: Context, book_id: str, name: Annotated[str, Body(embed=True)]
) -> dict[str, Any]:
    """画面に出す名前を変える（#72）。ID（フォルダ名）・URL・サイトの題は変えない。"""
    book = ctx.book_or_404(book_id)
    try:
        renamed = ctx.catalog.rename(book, name)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return summary(ctx, renamed)


class BookIdChangeRequest(BaseModel):
    """本の ID を移す先（英語の名前。英小文字・数字・ハイフン）。"""

    new_id: str


class BookIdChange(BaseModel):
    """ID を移したあとの本。former_ids は前の ID（古い URL でも開ける）。"""

    id: str
    former_ids: list[str]
    publish_slug: str


@router.post("/books/{book_id}/id", dependencies=protected)
def change_book_id(ctx: Context, book_id: str, request: BookIdChangeRequest) -> BookIdChange:
    """本の ID（books/ の下のフォルダ名）を英語の名前に移す（#207）。

    題から作ったフォルダ名（例：LLM_入門）の本を移すためのもの。本ごとの git・控えのリポジトリ・
    公開用の名前は変えない（公開用の名前がない本は、新しい ID を公開用の名前にもする）。
    規則に合わなければ 400、ほかの本と重なる・動いている本は 409。
    """
    book = ctx.book_or_404(book_id)
    try:
        moved = book_ids.change_book_id(ctx.catalog, ctx.supervisor, book, request.new_id)
    except ValueError as error:
        raise ApiProblem(400, "invalid_book_id", str(error)) from error
    except (FileExistsError, SlugTakenError) as error:
        raise ApiProblem(409, "book_id_taken", str(error)) from error
    except BookBusyError as error:
        raise ApiProblem(409, "book_busy", str(error)) from error
    except BookMissingError as error:
        raise ApiProblem(404, "book_missing", str(error)) from error
    return BookIdChange(
        id=moved.id, former_ids=list(moved.former_ids), publish_slug=moved.publish_slug
    )


@router.post("/books/{book_id}/settings/verify-code", dependencies=protected)
def set_verify_code(
    ctx: Context, book_id: str, enabled: Annotated[bool, Body(embed=True)]
) -> dict[str, Any]:
    """章のコードを検証役が動かして確かめるか（book.json の verify_code。#68）。"""
    book = ctx.book_or_404(book_id)
    books.set_verify_code(ctx.services(book), enabled)
    return summary(ctx, book)


@router.post("/books/{book_id}/settings/verify-domains", dependencies=protected)
def set_verify_domains(
    ctx: Context, book_id: str, domains: Annotated[list[str], Body(embed=True)]
) -> dict[str, Any]:
    """検証役が取りに行ってよいデータの置き場（book.json の verify_domains。#91）。"""
    book = ctx.book_or_404(book_id)
    try:
        books.set_verify_domains(ctx.services(book), domains)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return summary(ctx, book)


@router.delete("/books/{book_id}", dependencies=protected)
def delete_book(ctx: Context, book_id: str) -> dict[str, str]:
    """本のフォルダを、消さずに books/.trash/ に移す。動いている本は 409 で断る。"""
    book = ctx.book_or_404(book_id)
    # このサーバーの中で考えている途中のターン（考え中の印のファイルを書く前も含む）
    if ctx.intake_jobs.busy(book.id):
        raise HTTPException(409, INTAKE_THINKING)
    if ctx.chat_jobs.busy(book.id):
        raise HTTPException(409, CHAT_THINKING)
    try:
        moved = ctx.supervisor.move_to_trash(book)
    except BookBusyError as error:
        raise HTTPException(409, str(error)) from error
    except BookMissingError as error:
        raise HTTPException(404, str(error)) from error
    return {"id": book.id, "moved_to": moved.relative_to(ctx.catalog.books_dir).as_posix()}


@router.post("/books/{book_id}/start", dependencies=protected)
def start(ctx: Context, book_id: str, fresh: Annotated[bool, Body(embed=True)] = False):
    try:
        return ctx.supervisor.start(ctx.book_or_404(book_id), fresh=fresh).to_json()
    except BookMissingError as error:  # 本を引いたあとに消された
        raise HTTPException(404, str(error)) from error


@router.post("/books/{book_id}/restart", dependencies=protected)
def restart(ctx: Context, book_id: str):
    """道具を更新したあと、動いているループを新しいコードで続きから動かす。"""
    try:
        return ctx.supervisor.restart(ctx.book_or_404(book_id)).to_json()
    except BookMissingError as error:
        raise HTTPException(404, str(error)) from error


@router.post("/books/{book_id}/stop", dependencies=protected)
def stop(ctx: Context, book_id: str):
    try:
        return ctx.supervisor.stop(ctx.book_or_404(book_id)).to_json()
    except BookMissingError as error:
        raise HTTPException(404, str(error)) from error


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


@router.get("/books/{book_id}/documents")
def documents(ctx: Context, book_id: str) -> list[dict[str, Any]]:
    return books.plan_documents(ctx.services(ctx.book_or_404(book_id)))
