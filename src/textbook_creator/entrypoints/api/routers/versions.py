"""本のバージョンの記録（#86）：記録の一覧と、控え（非公開の GitHub リポジトリ）の先・作る・送る。

型は schemas/versions.py（#148）。控えのリポジトリは、本を作ったときに作る。作れなかった本と
前からある本は、ここから作る（#100）。

控えを送るのは git の push を待つので、初めては数十秒から数分かかる（同期の関数にして、FastAPI の
スレッドで動かす。仕事（202）にするのは #149）。
"""

from fastapi import APIRouter, Response

from textbook_creator.application import versioning
from textbook_creator.application.artifacts import chapter_at, chapters_at, progress_at
from textbook_creator.application.change_log import chapter_diff, version_changes
from textbook_creator.contracts.artifacts import ArtifactNotFoundError
from textbook_creator.domain.versioning import (
    BackupRepositoryError,
    UnknownVersionError,
    VersioningError,
)
from textbook_creator.entrypoints.api.deps import Context
from textbook_creator.entrypoints.api.headers import IfMatch
from textbook_creator.entrypoints.api.pagination import (
    DEFAULT_LIMIT,
    Cursor,
    Limit,
    decode_cursor,
    encode_cursor,
)
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.versions import (
    BackupStatus,
    BackupUpdate,
    ChapterDiff,
    VersionChanges,
    VersionChapters,
    VersionChapterText,
    VersionEntry,
    VersionPage,
    VersionProgress,
)

router = APIRouter()

NO_SLUG_FOR_BACKUP = (
    "先に公開用の名前（英語）を決めてください。"
    "控えのリポジトリは book-<公開用の名前> の名前で作ります"
)


def versioning_failed(what: str, error: VersioningError) -> ApiProblem:
    return ApiProblem(502, "versioning_failed", f"{what}：{error}")


def backup_status(data: dict, response: Response) -> BackupStatus:
    status = BackupStatus.of(data)
    response.headers["ETag"] = status.etag
    return status


@router.get("/books/{book_id}/versions")
def list_versions(
    ctx: Context, book_id: str, cursor: Cursor = None, limit: Limit = DEFAULT_LIMIT
) -> VersionPage:
    """記録の一覧（新しい順）。"""
    book = ctx.book_or_404(book_id)
    after = decode_cursor(cursor) if cursor is not None else None
    try:
        entries, next_commit = versioning.version_page(ctx.services(book), after, limit)
    except UnknownVersionError as error:
        raise ApiProblem(400, "invalid_cursor", str(error)) from error
    except VersioningError as error:
        raise versioning_failed("バージョンの記録を読めませんでした", error) from error
    return VersionPage(
        items=[VersionEntry.of(entry.to_json()) for entry in entries],
        next_cursor=encode_cursor(next_commit) if next_commit else None,
    )


@router.get("/books/{book_id}/versions/{book_version}/chapters")
def list_version_chapters(ctx: Context, book_id: str, book_version: str) -> VersionChapters:
    """本のバージョンの章の並び（約束 4）。同じバージョンなら、いつ読んでも同じものが返る。"""
    services = ctx.services_by_id(book_id)
    try:
        listing = chapters_at(services.versioning, book_id, book_version)
    except ArtifactNotFoundError as error:
        raise ApiProblem(404, "version_not_found", str(error)) from error
    except VersioningError as error:
        raise versioning_failed("バージョンの記録を読めませんでした", error) from error
    return VersionChapters.of(listing.model_dump(mode="json"))


@router.get("/books/{book_id}/versions/{book_version}/chapters/{chapter_id}")
def get_version_chapter(
    ctx: Context, book_id: str, book_version: str, chapter_id: str
) -> VersionChapterText:
    """本のバージョンの章 1 つの本文（約束 4）。"""
    services = ctx.services_by_id(book_id)
    try:
        chapter = chapter_at(services.versioning, book_id, book_version, chapter_id)
    except ArtifactNotFoundError as error:
        raise ApiProblem(404, "chapter_not_found", str(error)) from error
    except VersioningError as error:
        raise versioning_failed("バージョンの記録を読めませんでした", error) from error
    return VersionChapterText.of(chapter.model_dump(mode="json"))


@router.get("/books/{book_id}/versions/{book_version}/progress")
def get_version_progress(ctx: Context, book_id: str, book_version: str) -> VersionProgress:
    """本のバージョンの進み具合（約束 4。関門を通った章・脇に置いた章・仕上げ。#321）。"""
    services = ctx.services_by_id(book_id)
    try:
        progress = progress_at(services.versioning, book_id, book_version)
    except ArtifactNotFoundError as error:
        raise ApiProblem(404, "version_not_found", str(error)) from error
    except VersioningError as error:
        raise versioning_failed("バージョンの記録を読めませんでした", error) from error
    return VersionProgress.of(progress.model_dump(mode="json"))


@router.get("/books/{book_id}/versions/{book_version}/changes")
def list_version_changes(ctx: Context, book_id: str, book_version: str) -> VersionChanges:
    """記録 1 件で変わったもの（ひとつ前の記録と比べて本文が変わった章。#239）。"""
    services = ctx.services_by_id(book_id)
    try:
        changes = version_changes(services.versioning, book_id, book_version)
    except ArtifactNotFoundError as error:
        raise ApiProblem(404, "version_not_found", str(error)) from error
    except VersioningError as error:
        raise versioning_failed("バージョンの記録を読めませんでした", error) from error
    return VersionChanges.of(changes)


@router.get("/books/{book_id}/versions/{book_version}/chapters/{chapter_id}/diff")
def get_version_chapter_diff(
    ctx: Context, book_id: str, book_version: str, chapter_id: str
) -> ChapterDiff:
    """記録 1 件での章 1 つの本文の差分（段落・見出しなどのまとまりごと。#239）。"""
    services = ctx.services_by_id(book_id)
    try:
        diff = chapter_diff(services.versioning, book_id, book_version, chapter_id)
    except ArtifactNotFoundError as error:
        raise ApiProblem(404, "chapter_not_found", str(error)) from error
    except VersioningError as error:
        raise versioning_failed("バージョンの記録を読めませんでした", error) from error
    return ChapterDiff.of(diff)


@router.get("/books/{book_id}/backup")
def get_backup(ctx: Context, book_id: str, response: Response) -> BackupStatus:
    """控えの先と、送った状態。"""
    book = ctx.book_or_404(book_id)
    try:
        return backup_status(versioning.backup_view(ctx.services(book)), response)
    except VersioningError as error:
        raise versioning_failed("控えの状態を読めませんでした", error) from error


@router.put("/books/{book_id}/backup")
def set_backup(
    ctx: Context, book_id: str, request: BackupUpdate, response: Response, if_match: IfMatch
) -> BackupStatus:
    """控えを送る先を決め、すぐに送る（空なら送るのをやめる）。

    送れなかった理由は last_error に出る。
    """
    book = ctx.book_or_404(book_id)
    try:
        data = versioning.set_backup_remote(ctx.services(book), request.remote_url, if_match)
    except ValueError as error:
        raise ApiProblem(400, "invalid_backup_url", str(error)) from error
    except VersioningError as error:
        raise versioning_failed("控えの先を決められませんでした", error) from error
    return backup_status(data, response)


@router.post("/books/{book_id}/backup:create-repository")
def create_backup_repository(
    ctx: Context, book_id: str, response: Response, if_match: IfMatch
) -> BackupStatus:
    """book-<公開用の名前> の非公開リポジトリを GitHub に作り、控えの先にして送る（#100）。

    控えの先を書き換えるので、控えを読んだときの etag を If-Match に付ける（古ければ 412）。
    公開用の名前がまだなければ 400、リポジトリを作れなければ 502。
    """
    book = ctx.book_or_404(book_id)
    if not book.publish_slug:
        raise ApiProblem(400, "publish_slug_missing", NO_SLUG_FOR_BACKUP)
    try:
        data = versioning.create_backup_repository(
            ctx.services(book), ctx.backup_repositories, book.publish_slug, if_match
        )
    except BackupRepositoryError as error:
        raise ApiProblem(
            502, "backup_repository_failed", f"控えのリポジトリを作れませんでした：{error}"
        ) from error
    except VersioningError as error:
        raise versioning_failed("控えの先を決められませんでした", error) from error
    return backup_status(data, response)


@router.post("/books/{book_id}/backup:push")
def push_backup(ctx: Context, book_id: str, response: Response) -> BackupStatus:
    """まだ送っていない記録を控えに送る（送れなかった理由は last_error に出る）。"""
    book = ctx.book_or_404(book_id)
    try:
        return backup_status(versioning.push_backup(ctx.services(book)), response)
    except VersioningError as error:
        raise versioning_failed("控えに送れませんでした", error) from error
