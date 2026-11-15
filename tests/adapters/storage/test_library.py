"""本の一覧（adapters/storage/library.py）。domain の Book を返す。"""

import json
import os

import pytest

from textbook_creator.adapters.storage.library import Library
from textbook_creator.domain.book import Book


def test_create_returns_a_domain_book_with_its_meta(tmp_path):
    book = Library(tmp_path).create("  題  ", simulate=True)
    assert isinstance(book, Book)
    assert book.to_json() == {
        "id": "題",
        "name": "題",
        "root": str((tmp_path / "題").resolve()),
        "simulate": True,
        "created_at": book.created_at,
    }
    assert book.paths.root == book.root
    meta = json.loads(book.paths.meta_path.read_text(encoding="utf-8"))
    assert meta == {"name": "題", "simulate": True, "created_at": book.created_at}


def test_create_refuses_an_empty_name_and_an_existing_folder(tmp_path):
    library = Library(tmp_path)
    with pytest.raises(ValueError):
        library.create("   ")
    library.create("本")
    with pytest.raises(FileExistsError):
        library.create("本")


def test_books_lists_only_folders_with_book_json_newest_first(tmp_path):
    library = Library(tmp_path)
    assert Library(tmp_path / "missing").books() == []
    for name, created_at in (("古い", "2000-01-01"), ("新しい", "2001-01-01")):
        book = library.create(name)
        meta = json.loads(book.paths.meta_path.read_text(encoding="utf-8"))
        book.paths.meta_path.write_text(json.dumps({**meta, "created_at": created_at}))
    (tmp_path / "ただのフォルダ").mkdir()
    assert [book.id for book in library.books()] == ["新しい", "古い"]


def test_get_refuses_paths_outside_the_books_folder(tmp_path):
    library = Library(tmp_path / "books")
    library.create("本")
    assert library.get("本") is not None
    for book_id in ("../books/本", ".hidden", "missing"):
        assert library.get(book_id) is None
    assert not os.path.exists(tmp_path / "books" / ".hidden")


def test_files_in_the_books_folder_are_not_books(tmp_path):
    """Finder が置く .DS_Store などのファイルがあっても、一覧も取得も落ちない。"""
    library = Library(tmp_path)
    library.create("本")
    (tmp_path / ".DS_Store").write_bytes(b"\x00\x00\x00\x01Bud1")
    (tmp_path / "メモ.txt").write_text("", encoding="utf-8")
    assert [book.id for book in library.books()] == ["本"]
    assert library.get("メモ.txt") is None
