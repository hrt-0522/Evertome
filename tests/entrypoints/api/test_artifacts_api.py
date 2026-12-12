"""約束 4 の API：本のバージョンを指定して章を読む（#341）。"""

import json

from textbook_creator.adapters.versioning.git_versioning import GitBookVersioning
from textbook_creator.contracts.artifacts import (
    BookVersionChapters,
    BookVersionProgress,
    ChapterSummary,
    ChapterText,
)
from textbook_creator.domain.layout import BookPaths
from textbook_creator.entrypoints.api.schemas.versions import (
    VersionChapter,
    VersionChapters,
    VersionChapterText,
    VersionProgress,
)

from .conftest import NO_KEY


def recorded_book(library):
    book = library.create("本")
    (book.root / "design").mkdir(parents=True, exist_ok=True)
    design = {"outline": {"parts": [{"id": "p1", "chapters": [{"id": "ch01", "title": "一"}]}]}}
    (book.root / "design" / "v001.json").write_text(json.dumps(design), encoding="utf-8")
    (book.root / "manuscript" / "ch01").mkdir(parents=True, exist_ok=True)
    (book.root / "manuscript" / "ch01" / "draft.html").write_text("<p>本文</p>", encoding="utf-8")
    entry = GitBookVersioning(BookPaths(book.root)).record("1 章", push=False)
    assert entry is not None
    return book, entry.commit


def test_chapters_are_read_at_a_book_version(client, library):
    book, version = recorded_book(library)
    base = f"/api/v1/books/{book.id}/versions/{version}/chapters"

    listing = client.get(base)
    assert listing.status_code == 200, listing.text
    assert listing.json() == {
        "schema_version": "1",
        "book_id": book.id,
        "book_version": version,
        "design_version": 1,
        "chapters": [{"id": "ch01", "number": 1, "title": "一", "written": True}],
    }
    chapter = client.get(f"{base}/ch01")
    assert chapter.status_code == 200, chapter.text
    assert chapter.json()["html"] == "<p>本文</p>"
    assert chapter.json()["book_version"] == version

    assert client.get(base, headers=NO_KEY).status_code == 401


def test_missing_versions_and_chapters_are_404(client, library):
    book, version = recorded_book(library)
    unknown = client.get(f"/api/v1/books/{book.id}/versions/{'0' * 40}/chapters")
    assert unknown.status_code == 404
    assert unknown.json()["code"] == "version_not_found"
    missing = client.get(f"/api/v1/books/{book.id}/versions/{version}/chapters/ch09")
    assert missing.status_code == 404
    assert missing.json()["code"] == "chapter_not_found"
    assert client.get(f"/api/v1/books/none/versions/{version}/chapters").status_code == 404


def test_the_api_types_match_the_contract():
    pairs = (
        (VersionChapter, ChapterSummary),
        (VersionChapters, BookVersionChapters),
        (VersionChapterText, ChapterText),
        (VersionProgress, BookVersionProgress),
    )
    for api_type, contract_type in pairs:
        assert set(api_type.model_fields) == set(contract_type.model_fields)


def test_progress_is_read_at_a_book_version(client, library):
    book, version = recorded_book(library)
    response = client.get(f"/api/v1/books/{book.id}/versions/{version}/progress")
    assert response.status_code == 200, response.text
    assert response.json()["recorded"] is False
    missing = client.get(f"/api/v1/books/{book.id}/versions/{'0' * 40}/progress")
    assert missing.status_code == 404


def test_a_version_shows_its_changes_and_a_chapter_diff(client, library):
    """本の変更の記録（#239）：記録 1 件で変わった章と、本文の差分。"""
    book, first = recorded_book(library)
    (book.root / "manuscript" / "ch01" / "draft.html").write_text(
        "<p>本文を直した</p>", encoding="utf-8"
    )
    entry = GitBookVersioning(BookPaths(book.root)).record("直す", push=False)
    assert entry is not None
    base = f"/api/v1/books/{book.id}/versions/{entry.commit}"

    changes = client.get(f"{base}/changes")
    assert changes.status_code == 200, changes.text
    body = changes.json()
    assert body["parent"] == first
    assert [(item["chapter_id"], item["added"], item["removed"]) for item in body["chapters"]] == [
        ("ch01", 1, 1)
    ]
    diff = client.get(f"{base}/chapters/ch01/diff")
    assert diff.status_code == 200, diff.text
    assert [(block["kind"], block["text"]) for block in diff.json()["blocks"]] == [
        ("removed", "本文"),
        ("added", "本文を直した"),
    ]
    assert client.get(f"{base}/chapters/ch09/diff").status_code == 404
    assert client.get(f"/api/v1/books/{book.id}/versions/{'e' * 40}/changes").status_code == 404
