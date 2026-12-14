"""本の変更の記録（#239、ADR 0063）：記録 1 件で、どの章の本文がどれだけ変わったかと、その差分。

読むのは本ごとの git の記録だけ（約束 4 と同じ。作業中のファイルは読まない）。比べるのは記録と、
そのひとつ前の記録。章の題と番号は、その記録の設計書から（消えた章は、ひとつ前の記録の設計書から）。
差分の規則は domain/changes.py。
"""

from typing import Any

from evertome.contracts.artifacts import ArtifactNotFoundError, ChapterSummary
from evertome.generation.application.artifacts import (
    DRAFT_NAME,
    MANUSCRIPT_DIRECTORY,
    chapters_at,
    draft_path,
)
from evertome.generation.domain.changes import blocks_of, count_changes, diff_blocks
from evertome.generation.domain.design import CHAPTER_ID
from evertome.generation.domain.ports import BookVersioning
from evertome.generation.domain.versioning import UnknownVersionError


def chapter_of_path(path: str) -> str | None:
    """manuscript/ch01/draft.html → ch01。章の原稿でなければ None。"""
    parts = path.split("/")
    if len(parts) == 3 and parts[0] == MANUSCRIPT_DIRECTORY and parts[2] == DRAFT_NAME:
        return parts[1]
    return None


def draft_blocks(versioning: BookVersioning, version: str | None, chapter_id: str) -> list[str]:
    if version is None:
        return []
    content = versioning.read_file(version, draft_path(chapter_id))
    return blocks_of(content.decode("utf-8")) if content is not None else []


def summaries(
    versioning: BookVersioning, book_id: str, version: str | None
) -> dict[str, ChapterSummary]:
    if version is None:
        return {}
    return {chapter.id: chapter for chapter in chapters_at(versioning, book_id, version).chapters}


def parent_or_not_found(versioning: BookVersioning, version: str) -> str | None:
    try:
        return versioning.parent_of(version)
    except UnknownVersionError as error:
        raise ArtifactNotFoundError(str(error)) from error


def describe(
    chapter_id: str, now: dict[str, ChapterSummary], before: dict[str, ChapterSummary]
) -> tuple[int | None, str]:
    summary = now.get(chapter_id) or before.get(chapter_id)
    return (summary.number, summary.title) if summary else (None, "")


def version_changes(versioning: BookVersioning, book_id: str, version: str) -> dict[str, Any]:
    """記録 1 件で変わった章（設計書の並び順）と、ほかに変わったファイルの数。

    記録にない版は ArtifactNotFoundError。
    """
    parent = parent_or_not_found(versioning, version)
    paths = versioning.changed_paths(version)
    now = summaries(versioning, book_id, version)
    before = summaries(versioning, book_id, parent)
    order = {chapter_id: index for index, chapter_id in enumerate([*now, *before])}
    chapter_ids = sorted(
        {chapter_id for path in paths if (chapter_id := chapter_of_path(path))},
        key=lambda chapter_id: (order.get(chapter_id, len(order)), chapter_id),
    )
    chapters = []
    for chapter_id in chapter_ids:
        old = draft_blocks(versioning, parent, chapter_id)
        new = draft_blocks(versioning, version, chapter_id)
        added, removed = count_changes(diff_blocks(old, new))
        number, title = describe(chapter_id, now, before)
        status = "added" if not old and new else "removed" if old and not new else "changed"
        chapters.append(
            {
                "chapter_id": chapter_id,
                "number": number,
                "title": title,
                "status": status,
                "added": added,
                "removed": removed,
            }
        )
    return {
        "book_id": book_id,
        "book_version": version,
        "parent": parent,
        "chapters": chapters,
        "other_files": len(paths) - len(chapter_ids),
    }


def chapter_diff(
    versioning: BookVersioning, book_id: str, version: str, chapter_id: str
) -> dict[str, Any]:
    """記録 1 件での章 1 つの本文の差分。どちらの記録にも原稿がなければ ArtifactNotFoundError。"""
    if not CHAPTER_ID.match(chapter_id):
        raise ArtifactNotFoundError(f"章の ID の書き方ではありません：{chapter_id[:40]}")
    parent = parent_or_not_found(versioning, version)
    old = draft_blocks(versioning, parent, chapter_id)
    new = draft_blocks(versioning, version, chapter_id)
    has_draft = any(
        candidate is not None and versioning.read_file(candidate, draft_path(chapter_id))
        for candidate in (version, parent)
    )
    if not has_draft:
        raise ArtifactNotFoundError(f"この記録とひとつ前の記録に章の原稿がありません：{chapter_id}")
    number, title = describe(
        chapter_id,
        summaries(versioning, book_id, version),
        summaries(versioning, book_id, parent),
    )
    blocks = diff_blocks(old, new)
    added, removed = count_changes(blocks)
    return {
        "book_id": book_id,
        "book_version": version,
        "parent": parent,
        "chapter_id": chapter_id,
        "number": number,
        "title": title,
        "added": added,
        "removed": removed,
        "blocks": blocks,
    }
