"""本の変更の記録（#239）：記録 1 件で、どの章の本文がどれだけ変わったかと、その差分。

本物の git で確かめる。
"""

import json
from pathlib import Path

import pytest

from evertome.contracts.artifacts import ArtifactNotFoundError
from evertome.generation.adapters.versioning.git_versioning import GitBookVersioning
from evertome.generation.application.change_log import chapter_diff, version_changes
from evertome.generation.domain.layout import BookPaths


def outline(*chapters: tuple[str, str]) -> str:
    parts = [{"id": "p1", "chapters": [{"id": cid, "title": title} for cid, title in chapters]}]
    return json.dumps({"outline": {"title": "本", "parts": parts}})


def write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def book(tmp_path) -> Path:
    root = tmp_path / "books" / "hon"
    write(root, "book.json", '{"name": "本"}\n')
    write(root, "design/v001.json", outline(("ch01", "はじめに"), ("ch02", "続き")))
    write(root, "manuscript/ch01/draft.html", "<h1>はじめに</h1><p>一</p><p>二</p>\n")
    return root


@pytest.fixture
def versioning(book) -> GitBookVersioning:
    return GitBookVersioning(BookPaths(book))


def record(versioning: GitBookVersioning, message: str) -> str:
    entry = versioning.record(message, push=False)
    assert entry is not None
    return entry.commit


def test_a_record_lists_the_chapters_it_changed(book, versioning):
    first = record(versioning, "1 章")
    write(book, "manuscript/ch01/draft.html", "<h1>はじめに</h1><p>一</p><p>二を直した</p>\n")
    write(book, "manuscript/ch02/draft.html", "<h1>続き</h1><p>三</p>\n")
    write(book, "write/progress.json", "{}")
    second = record(versioning, "直す")

    changes = version_changes(versioning, "hon", second)
    assert changes["parent"] == first
    assert [
        (
            item["chapter_id"],
            item["number"],
            item["title"],
            item["status"],
            item["added"],
            item["removed"],
        )
        for item in changes["chapters"]
    ] == [("ch01", 1, "はじめに", "changed", 1, 1), ("ch02", 2, "続き", "added", 2, 0)]
    assert changes["other_files"] == 1

    initial = version_changes(versioning, "hon", first)
    assert initial["parent"] is None
    assert [item["status"] for item in initial["chapters"]] == ["added"]


def test_a_chapter_diff_shows_the_paragraphs_that_changed(book, versioning):
    record(versioning, "1 章")
    write(book, "manuscript/ch01/draft.html", "<h1>はじめに</h1><p>一</p><p>二を直した</p>\n")
    second = record(versioning, "直す")

    diff = chapter_diff(versioning, "hon", second, "ch01")
    assert (diff["chapter_id"], diff["title"]) == ("ch01", "はじめに")
    assert [(block["kind"], block["text"]) for block in diff["blocks"]][-2:] == [
        ("removed", "二"),
        ("added", "二を直した"),
    ]
    with pytest.raises(ArtifactNotFoundError):
        chapter_diff(versioning, "hon", second, "ch09")


def test_an_unknown_version_is_not_found(versioning):
    record(versioning, "1 章")
    with pytest.raises(ArtifactNotFoundError):
        version_changes(versioning, "hon", "d" * 40)
