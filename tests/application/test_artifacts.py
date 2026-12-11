"""約束 4：本のバージョンを指定して章を読む（#341）。本物の git で確かめる。"""

import json
import re
from pathlib import Path

import pytest

from textbook_creator.adapters.versioning.git_versioning import GitBookVersioning
from textbook_creator.application.artifacts import (
    BookArtifactReader,
    chapter_at,
    chapters_at,
    progress_at,
)
from textbook_creator.contracts.artifacts import (
    BOOK_VERSION_PATTERN,
    ArtifactNotFoundError,
    ArtifactReader,
)
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.versioning import COMMIT_PATTERN
from textbook_creator.evaluations.adapters.artifacts import ArtifactChapterReader
from textbook_creator.evaluations.domain.ports import ChapterReader


def outline(*chapters: tuple[str, str]) -> dict:
    return {
        "outline": {
            "title": "本",
            "parts": [
                {"id": "p1", "chapters": [{"id": cid, "title": title} for cid, title in chapters]}
            ],
        }
    }


def write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def book(tmp_path) -> Path:
    root = tmp_path / "books" / "hon"
    write(root, "book.json", '{"name": "本"}\n')
    write(root, "design/v001.json", json.dumps(outline(("ch01", "はじめに"))))
    write(root, "manuscript/ch01/draft.html", "<p>一つめ</p>\n")
    return root


@pytest.fixture
def versioning(book) -> GitBookVersioning:
    return GitBookVersioning(BookPaths(book))


def record(versioning: GitBookVersioning, message: str) -> str:
    entry = versioning.record(message, push=False)
    assert entry is not None
    return entry.commit


def test_a_version_keeps_its_chapters_after_the_book_changes(book, versioning):
    first = record(versioning, "1 章")
    write(book, "design/v002.json", json.dumps(outline(("ch01", "はじめに"), ("ch02", "続き"))))
    write(book, "manuscript/ch01/draft.html", "<p>書き直した</p>\n")
    second = record(versioning, "2 章")
    write(book, "manuscript/ch01/draft.html", "<p>まだ記録していない</p>\n")

    old = chapters_at(versioning, "hon", first)
    assert old.design_version == 1
    assert [(c.id, c.number, c.title, c.written) for c in old.chapters] == [
        ("ch01", 1, "はじめに", True)
    ]
    assert chapter_at(versioning, "hon", first, "ch01").html == "<p>一つめ</p>\n"
    assert chapter_at(versioning, "hon", first, "ch01") == chapter_at(
        versioning, "hon", first, "ch01"
    )

    new = chapters_at(versioning, "hon", second)
    assert new.design_version == 2
    assert [(c.id, c.written) for c in new.chapters] == [("ch01", True), ("ch02", False)]
    # 作業中のファイルは読まない
    assert chapter_at(versioning, "hon", second, "ch01").html == "<p>書き直した</p>\n"


def test_missing_versions_and_chapters_are_not_found(versioning):
    version = record(versioning, "1 章")
    with pytest.raises(ArtifactNotFoundError):
        chapters_at(versioning, "hon", "0" * 40)
    with pytest.raises(ArtifactNotFoundError):
        chapters_at(versioning, "hon", "HEAD")
    with pytest.raises(ArtifactNotFoundError, match="設計書にない章"):
        chapter_at(versioning, "hon", version, "ch09")


def test_a_designed_chapter_without_a_draft_is_not_found(book, versioning):
    write(book, "design/v002.json", json.dumps(outline(("ch01", "一"), ("ch02", "二"))))
    version = record(versioning, "設計")
    with pytest.raises(ArtifactNotFoundError, match="原稿がありません"):
        chapter_at(versioning, "hon", version, "ch02")


def test_a_version_before_any_design_has_no_chapters(tmp_path):
    root = tmp_path / "hon"
    write(root, "book.json", "{}\n")
    versioning = GitBookVersioning(BookPaths(root))
    listing = chapters_at(versioning, "hon", record(versioning, "はじめ"))
    assert listing.design_version is None
    assert listing.chapters == ()


def test_the_reader_finds_the_book_and_feeds_the_evaluations(versioning):
    version = record(versioning, "1 章")
    reader = BookArtifactReader(lambda book_id: versioning if book_id == "hon" else None)
    assert isinstance(reader, ArtifactReader)
    with pytest.raises(ArtifactNotFoundError, match="本がありません"):
        reader.chapters("other", version)

    chapters = ArtifactChapterReader(reader)
    assert isinstance(chapters, ChapterReader)
    assert chapters.chapter_ids("hon", version) == ["ch01"]
    chapter = chapters.read_chapter("hon", version, "ch01")
    assert (chapter.book_version, chapter.title, chapter.html) == (
        version,
        "はじめに",
        "<p>一つめ</p>\n",
    )


def test_the_contract_accepts_the_same_versions_as_the_record():
    assert re.compile(BOOK_VERSION_PATTERN).pattern == COMMIT_PATTERN.pattern


def progress_file(*chapters: tuple[str, str]) -> str:
    return json.dumps(
        {
            "design_version": "v001",
            "chapters": [
                {"id": cid, "title": cid, "part_id": "p1", "plan_digest": "x", "status": status}
                for cid, status in chapters
            ],
        }
    )


def test_progress_is_read_at_a_version(book, versioning):
    before = record(versioning, "進み具合の記録がまだない")
    write(book, "write/progress.json", progress_file(("ch01", "passed"), ("ch02", "needs_human")))
    written = record(versioning, "書いた")
    write(book, "finish/state.json", '{"status": "completed"}')
    finished = record(versioning, "仕上げた")

    empty = progress_at(versioning, "hon", before)
    assert (empty.recorded, empty.passed, empty.finished) == (False, (), False)
    progress = progress_at(versioning, "hon", written)
    assert (progress.recorded, progress.passed, progress.set_aside, progress.unwritten) == (
        True,
        ("ch01",),
        ("ch02",),
        (),
    )
    assert progress.finished is False
    assert progress_at(versioning, "hon", finished).finished is True
    with pytest.raises(ArtifactNotFoundError):
        progress_at(versioning, "hon", "0" * 40)
