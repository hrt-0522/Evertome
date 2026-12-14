"""約束 4（成果物を読む口）の生成の側：本のバージョンを指定して、章の並びと本文を読む（#341）。

読むのは本ごとの git の記録だけで、作業中のファイルは読まない。ループが書いているあいだに読んでも、
同じバージョンなら同じものが返る。

- 章の並びと題：そのバージョンにある最新の設計書（design/vNNN.json）の構成から
- 本文：そのバージョンの原稿（manuscript/<章>/draft.html）
- 進み具合：そのバージョンの write/progress.json と finish/state.json（#321）
- 付録は章の番号を持たないので、今は返さない（採点で要るようになったら約束に足す）
"""

import json
from collections.abc import Callable
from typing import Any

from evertome.contracts.artifacts import (
    ArtifactNotFoundError,
    BookVersionChapters,
    BookVersionProgress,
    ChapterSummary,
    ChapterText,
)
from evertome.generation.application.records import Finishing
from evertome.generation.domain.book import Progress
from evertome.generation.domain.design import chapter_numbers
from evertome.generation.domain.ports import BookVersioning
from evertome.generation.domain.versioning import UnknownVersionError

DESIGN_DIRECTORY = "design"
MANUSCRIPT_DIRECTORY = "manuscript"
DRAFT_NAME = "draft.html"
PROGRESS_PATH = "write/progress.json"
FINISH_STATE_PATH = "finish/state.json"


def draft_path(chapter_id: str) -> str:
    return f"{MANUSCRIPT_DIRECTORY}/{chapter_id}/{DRAFT_NAME}"


def design_version_number(path: str) -> int | None:
    """design/v003.json → 3。設計書のバージョンのファイルでなければ None。"""
    directory, _, name = path.rpartition("/")
    if directory != DESIGN_DIRECTORY or not name.endswith(".json"):
        return None
    stem = name.removesuffix(".json")
    if len(stem) != 4 or stem[0] != "v" or not stem[1:].isdigit():
        return None
    return int(stem[1:])


def latest_design(
    versioning: BookVersioning, book_version: str
) -> tuple[int, dict[str, Any]] | None:
    numbered = [
        (number, path)
        for path in versioning.list_files(book_version, DESIGN_DIRECTORY)
        if (number := design_version_number(path)) is not None
    ]
    if not numbered:
        return None
    number, path = max(numbered)
    content = versioning.read_file(book_version, path)
    if content is None:
        return None
    return number, json.loads(content)


def chapters_at(versioning: BookVersioning, book_id: str, book_version: str) -> BookVersionChapters:
    """本のバージョンの章の並び。記録にないバージョンは ArtifactNotFoundError。"""
    try:
        design = latest_design(versioning, book_version)
        written = set(versioning.list_files(book_version, MANUSCRIPT_DIRECTORY))
    except UnknownVersionError as error:
        raise ArtifactNotFoundError(str(error)) from error
    if design is None:
        return BookVersionChapters(
            book_id=book_id, book_version=book_version, design_version=None, chapters=()
        )
    design_version, document = design
    outline = document.get("outline", {})
    numbers = chapter_numbers(outline)
    chapters = tuple(
        ChapterSummary(
            id=chapter["id"],
            number=numbers[chapter["id"]],
            title=chapter.get("title", ""),
            written=draft_path(chapter["id"]) in written,
        )
        for part in outline.get("parts", [])
        for chapter in part.get("chapters", [])
    )
    return BookVersionChapters(
        book_id=book_id,
        book_version=book_version,
        design_version=design_version,
        chapters=chapters,
    )


def chapter_at(
    versioning: BookVersioning, book_id: str, book_version: str, chapter_id: str
) -> ChapterText:
    """本のバージョンの章 1 つの本文。章が設計書にないか、原稿がなければ ArtifactNotFoundError。"""
    listing = chapters_at(versioning, book_id, book_version)
    summary = next((chapter for chapter in listing.chapters if chapter.id == chapter_id), None)
    if summary is None:
        raise ArtifactNotFoundError(f"このバージョンの設計書にない章です：{chapter_id}")
    content = versioning.read_file(book_version, draft_path(chapter_id))
    if content is None:
        raise ArtifactNotFoundError(f"このバージョンには章の原稿がありません：{chapter_id}")
    return ChapterText(
        book_id=book_id,
        book_version=book_version,
        chapter_id=chapter_id,
        number=summary.number,
        title=summary.title,
        html=content.decode("utf-8"),
    )


def read_json_at(versioning: BookVersioning, book_version: str, path: str) -> dict[str, Any] | None:
    content = versioning.read_file(book_version, path)
    return json.loads(content) if content is not None else None


def progress_at(versioning: BookVersioning, book_id: str, book_version: str) -> BookVersionProgress:
    """本のバージョンの進み具合。記録にないバージョンは ArtifactNotFoundError。"""
    try:
        progress_data = read_json_at(versioning, book_version, PROGRESS_PATH)
        finish_state = read_json_at(versioning, book_version, FINISH_STATE_PATH) or {}
    except UnknownVersionError as error:
        raise ArtifactNotFoundError(str(error)) from error
    progress = Progress.model_validate(progress_data) if progress_data else None
    chapters = progress.chapters if progress else []
    return BookVersionProgress(
        book_id=book_id,
        book_version=book_version,
        recorded=progress is not None,
        passed=tuple(chapter.id for chapter in chapters if chapter.status == "passed"),
        set_aside=tuple(chapter.id for chapter in chapters if chapter.status == "needs_human"),
        unwritten=tuple(chapter.id for chapter in chapters if chapter.status == "todo"),
        finished=finish_state.get("status") in Finishing.FINISHED,
    )


class BookArtifactReader:
    """約束 4 の ArtifactReader。本の ID から、その本のバージョンの記録を開いて読む。

    open_versioning は、本がなければ None を返す。
    """

    def __init__(self, open_versioning: Callable[[str], BookVersioning | None]) -> None:
        self.open_versioning = open_versioning

    def versioning_of(self, book_id: str) -> BookVersioning:
        versioning = self.open_versioning(book_id)
        if versioning is None:
            raise ArtifactNotFoundError(f"本がありません：{book_id}")
        return versioning

    def chapters(self, book_id: str, book_version: str) -> BookVersionChapters:
        return chapters_at(self.versioning_of(book_id), book_id, book_version)

    def chapter(self, book_id: str, book_version: str, chapter_id: str) -> ChapterText:
        return chapter_at(self.versioning_of(book_id), book_id, book_version, chapter_id)

    def progress(self, book_id: str, book_version: str) -> BookVersionProgress:
        return progress_at(self.versioning_of(book_id), book_id, book_version)
