"""本：一覧・作る・見る・名前・ID・ゴミ箱、本の設定、進行（Start・Stop・Restart）、サーバーの様子、
書き出した本（site/）、設計書の文書。型は schemas/books.py（#144）。"""

import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse

from evertome.entrypoints.api.book_pages import site_headers
from evertome.entrypoints.api.deps import (
    ApiContext,
    Context,
)
from evertome.entrypoints.api.headers import IfMatch
from evertome.entrypoints.api.pagination import DEFAULT_LIMIT, Cursor, Limit, paginate
from evertome.entrypoints.api.problems import ApiProblem
from evertome.entrypoints.api.schemas.books import (
    BookCreate,
    BookIdChange,
    BookIdChangeRequest,
    BookPage,
    BookSettings,
    BookSettingsUpdate,
    BookSummary,
    BookTrashed,
    BookUpdate,
    CreatedBook,
    Health,
    LoopStart,
    LoopStatus,
    ServerInfo,
)
from evertome.entrypoints.api.schemas.finish import PlanDocuments
from evertome.entrypoints.api.version import API_PREFIX, API_VERSION
from evertome.generation.application import book_ids, book_settings, books, status
from evertome.generation.application.new_book import create_book as create_new_book
from evertome.generation.application.publishing import SlugTakenError
from evertome.generation.application.services import settings_of
from evertome.generation.application.supervisor import (
    CHAT_THINKING,
    INTAKE_THINKING,
    BookBusyError,
    BookMissingError,
)
from evertome.generation.domain.book import Book

logger = logging.getLogger(__name__)
router = APIRouter()
UNREADABLE = "この本の記録を読めません。理由はサーバーのログにあります。"


def summary_data(ctx: ApiContext, book: Book) -> dict:
    services = ctx.services(book)
    data = books.book_summary(services, book)
    data["your_turn"] = status.your_turn(data, status.intake_facts(services))
    try:
        data["status"] = ctx.supervisor.status(book).to_json()
    except Exception as error:  # 一覧は、壊れた本があっても出す
        data["error"] = str(error)
    return data


def summary(ctx: ApiContext, book: Book) -> BookSummary:
    return BookSummary.of(summary_data(ctx, book))


def listed_summary(ctx: ApiContext, book: Book) -> BookSummary:
    """一覧に出すまとめ。1 冊の記録が読めないせいで、ほかの本まで見えなくしない。

    読めない本は、名前と読めなかった理由だけを出す。その本を開くとエラーになる
    （足りない中身を、正しいもののように見せない）。
    """
    try:
        return summary(ctx, book)
    except Exception:  # どんな壊れ方でも、理由を残してほかの本を出す
        logger.exception("本のまとめを作れない：%s", book.id)
        return BookSummary.of(books.unreadable_summary(ctx.services(book), book, UNREADABLE))


def missing_book(error: BookMissingError) -> ApiProblem:
    return ApiProblem(404, "book_missing", str(error))


@router.get("/health")
def health() -> Health:
    """生きているか（鍵なしで読める）。"""
    return Health(ok=True)


@router.get("/server")
def server(ctx: Context) -> ServerInfo:
    """サーバーの様子。code_outdated なら、画面の上に起こし直すよう知らせる。worker_running が
    false なら、仕事を動かすワーカーが動いていないことを知らせる（#270）。"""
    return ServerInfo(
        api_version=API_VERSION,
        books_dir=str(ctx.catalog.books_dir),
        started_at=ctx.started_at,
        code_outdated=ctx.code_outdated(),
        worker_running=ctx.worker_running(),
    )


@router.get("/books")
def list_books(ctx: Context, cursor: Cursor = None, limit: Limit = DEFAULT_LIMIT) -> BookPage:
    """本の一覧（新しく作った順）。"""
    page, next_cursor = paginate(
        ctx.catalog.books(),
        key=lambda book: f"{book.created_at}\x00{book.id}",
        cursor=cursor,
        limit=limit,
        descending=True,
    )
    return BookPage(items=[listed_summary(ctx, book) for book in page], next_cursor=next_cursor)


@router.post("/books", status_code=201)
def create_book(ctx: Context, request: BookCreate, response: Response) -> CreatedBook:
    """新しい本。slug は公開用の名前（英語）で、控えのリポジトリ book-<slug> も作る（#100）。

    控えのリポジトリを作れなくても本は作り、backup_error に理由を入れて返す。
    """
    try:
        ctx.catalog.validate_sources(request.sources)
    except ValueError as error:
        raise ApiProblem(409, "sources_unavailable", str(error)) from error
    try:
        created = create_new_book(
            ctx.catalog,
            ctx.open_book,
            ctx.backup_repositories,
            request.name,
            request.slug,
            request.simulate,
            experiment=request.experiment,
            model_lineup=request.model_lineup,
            sources=request.sources,
        )
    except ValueError as error:
        raise ApiProblem(400, "invalid_book", str(error)) from error
    except (FileExistsError, SlugTakenError) as error:
        raise ApiProblem(409, "book_exists", str(error)) from error
    response.headers["Location"] = f"{API_PREFIX}/books/{created.book.id}"
    return CreatedBook.of({**summary_data(ctx, created.book), "backup_error": created.backup_error})


@router.get("/books/{book_id}")
def book_detail(ctx: Context, book_id: str, response: Response) -> BookSummary:
    found = summary(ctx, ctx.book_or_404(book_id))
    response.headers["ETag"] = found.etag
    return found


@router.patch("/books/{book_id}")
def update_book(
    ctx: Context, book_id: str, request: BookUpdate, response: Response, if_match: IfMatch
) -> BookSummary:
    """画面に出す名前を変える（#72）。ID（フォルダ名）・URL・サイトの題は変えない。"""
    book = ctx.book_or_404(book_id)
    try:
        renamed = book_settings.rename(
            ctx.catalog, ctx.services(book), book, if_match, request.name
        )
    except book_settings.StaleBookError as error:
        raise ApiProblem(412, "precondition_failed", str(error)) from error
    except ValueError as error:
        raise ApiProblem(400, "invalid_name", str(error)) from error
    updated = summary(ctx, renamed)
    response.headers["ETag"] = updated.etag
    return updated


@router.post("/books/{book_id}:change-id")
def change_book_id(
    ctx: Context, book_id: str, request: BookIdChangeRequest, if_match: IfMatch
) -> BookIdChange:
    """本の ID（books/ の下のフォルダ名）を英語の名前に移す（#207）。

    題から作ったフォルダ名（例：LLM_入門）の本を移すためのもの。本ごとの git・控えのリポジトリ・
    公開用の名前は変えない（公開用の名前がない本は、新しい ID を公開用の名前にもする）。
    規則に合わなければ 400、ほかの本と重なる・動いている本は 409、読んだあとに直されていれば 412。
    """
    book = ctx.book_or_404(book_id)
    book_settings.check_etag(ctx.services(book), if_match)
    try:
        moved = book_ids.change_book_id(ctx.catalog, ctx.supervisor, book, request.new_id)
    except ValueError as error:
        raise ApiProblem(400, "invalid_book_id", str(error)) from error
    except (FileExistsError, SlugTakenError) as error:
        raise ApiProblem(409, "book_id_taken", str(error)) from error
    except BookBusyError as error:
        raise ApiProblem(409, "book_busy", str(error)) from error
    except BookMissingError as error:
        raise missing_book(error) from error
    return BookIdChange(
        id=moved.id, former_ids=list(moved.former_ids), publish_slug=moved.publish_slug
    )


@router.delete("/books/{book_id}")
def delete_book(ctx: Context, book_id: str) -> BookTrashed:
    """本のフォルダを、消さずに books/.trash/ に移す。動いている本は 409 で断る。"""
    book = ctx.book_or_404(book_id)
    # このサーバーの中で考えている途中のターン（考え中の印のファイルを書く前も含む）
    if ctx.intake_jobs.busy(book.id):
        raise ApiProblem(409, "book_busy", INTAKE_THINKING)
    if ctx.chat_jobs.busy(book.id):
        raise ApiProblem(409, "book_busy", CHAT_THINKING)
    try:
        moved = ctx.supervisor.move_to_trash(book)
    except BookBusyError as error:
        raise ApiProblem(409, "book_busy", str(error)) from error
    except BookMissingError as error:
        raise missing_book(error) from error
    return BookTrashed(id=book.id, moved_to=moved.relative_to(ctx.catalog.books_dir).as_posix())


# ---- 本の設定 ----


@router.get("/books/{book_id}/settings")
def get_book_settings(ctx: Context, book_id: str, response: Response) -> BookSettings:
    settings = BookSettings.of(books.book_settings(ctx.services(ctx.book_or_404(book_id))))
    response.headers["ETag"] = settings.etag
    return settings


@router.patch("/books/{book_id}/settings")
def update_book_settings(
    ctx: Context,
    book_id: str,
    request: BookSettingsUpdate,
    response: Response,
    if_match: IfMatch,
) -> BookSettings:
    """送った設定だけを変える（全部を確かめてから 1 回で書く）。

    コードの検証（verify_code。#68）は次の章の周から効く。取りに行ってよい場所（verify_domains。#91）、
    自動で直すか（auto_revise）、公開用の名前（publish_slug。#74。重なれば 409）。
    """
    book = ctx.book_or_404(book_id)
    services = ctx.services(book)
    try:
        current = settings_of(services)
        if request.sources is not None:
            current.check_source_model()
            if (
                ctx.supervisor.busy_reason(book)
                or ctx.chat_jobs.busy(book.id)
                or ctx.intake_jobs.busy(book.id)
            ):
                raise ApiProblem(409, "book_busy", "停止後に情報源を変更してください")
        ctx.catalog.validate_sources(
            request.sources or current.sources,
            current.verify_code if request.verify_code is None else request.verify_code,
        )

        def apply_settings() -> None:
            book_settings.update_settings(
                ctx.catalog, services, book, if_match, request.model_dump(exclude_none=True)
            )

        if request.sources is None:
            apply_settings()
        elif not ctx.supervisor.run_while_idle(book, apply_settings):
            raise ApiProblem(409, "book_busy", "停止後に情報源を変更してください")
    except book_settings.StaleBookError as error:
        raise ApiProblem(412, "precondition_failed", str(error)) from error
    except SlugTakenError as error:
        raise ApiProblem(409, "slug_taken", str(error)) from error
    except ValueError as error:
        raise ApiProblem(400, "invalid_settings", str(error)) from error
    settings = BookSettings.of(books.book_settings(services))
    response.headers["ETag"] = settings.etag
    return settings


# ---- 進行（ループ） ----


@router.get("/books/{book_id}/loop")
def get_loop(ctx: Context, book_id: str) -> LoopStatus:
    """動かしたいか・動いているか・見ているフェーズと次のフェーズ。"""
    try:
        return LoopStatus.of(ctx.supervisor.status(ctx.book_or_404(book_id)).to_json())
    except BookMissingError as error:
        raise missing_book(error) from error


def check_source_access(ctx: Context, book_id: str) -> None:
    meta = settings_of(ctx.services(ctx.book_or_404(book_id)))
    if meta.sources is not None:
        try:
            meta.check_source_model()
            ctx.catalog.validate_sources(meta.sources, meta.verify_code)
        except ValueError as error:
            raise ApiProblem(400, "invalid_settings", str(error)) from error


@router.post("/books/{book_id}/loop:start")
def start_loop(ctx: Context, book_id: str, request: LoopStart) -> LoopStatus:
    """ループを動かす。fresh なら最初から（続きからなら {} を送る）。"""
    fresh = request.fresh
    try:
        check_source_access(ctx, book_id)
        return LoopStatus.of(ctx.supervisor.start(ctx.book_or_404(book_id), fresh=fresh).to_json())
    except BookMissingError as error:  # 本を引いたあとに消された
        raise missing_book(error) from error


@router.post("/books/{book_id}/loop:restart")
def restart_loop(ctx: Context, book_id: str) -> LoopStatus:
    """道具を更新したあと、動いているループを新しいコードで続きから動かす。"""
    try:
        check_source_access(ctx, book_id)
        return LoopStatus.of(ctx.supervisor.restart(ctx.book_or_404(book_id)).to_json())
    except BookMissingError as error:
        raise missing_book(error) from error


@router.post("/books/{book_id}/loop:stop")
def stop_loop(ctx: Context, book_id: str) -> LoopStatus:
    try:
        return LoopStatus.of(ctx.supervisor.stop(ctx.book_or_404(book_id)).to_json())
    except BookMissingError as error:
        raise missing_book(error) from error


@router.get("/books/{book_id}/site/{file_path:path}", include_in_schema=False)
def book_site(ctx: Context, request: Request, book_id: str, file_path: str) -> FileResponse:
    """書き出した本（site/）を開く。site/ の外は見せない。ページのできることは ADR 0123。"""
    site_dir = ctx.book_or_404(book_id).paths.site_dir.resolve()
    target = (site_dir / (file_path or "index.html")).resolve()
    if target.is_dir():
        target = target / "index.html"
    if not target.is_relative_to(site_dir) or not target.is_file():
        raise HTTPException(404, "ありません")
    return FileResponse(target, headers=site_headers(request, book_id, target.name))


@router.get("/books/{book_id}/documents")
def documents(
    ctx: Context,
    book_id: str,
    lang: Annotated[
        books.DocumentLanguage,
        Query(description="見出しと決まった文の言語（本の中身は本の言語のまま。#460）"),
    ] = "ja",
) -> PlanDocuments:
    """計画の文書：設計書・決めきれなかったこと・計画レビュー（あるものだけ）。"""
    services = ctx.services(ctx.book_or_404(book_id))
    return PlanDocuments.of({"items": books.plan_documents(services, lang)})
