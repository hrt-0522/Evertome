"""本の一覧（adapters/storage/library.py）。domain の Book を返す。"""

import json
import os

import pytest

from textbook_creator.adapters.storage.conversations import IntakeStore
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
        "publish_slug": "",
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


def test_move_to_trash_moves_the_folder_under_dot_trash_and_keeps_its_contents(tmp_path):
    library = Library(tmp_path)
    book = library.create("消す本")
    other = library.create("残す本")
    (book.root / "write").mkdir()
    (book.root / "write" / "ch01.html").write_text("本文", encoding="utf-8")

    moved = library.move_to_trash(book)

    assert not book.root.exists()
    assert moved.parent == tmp_path / ".trash"
    assert moved.name.startswith("消す本-")
    assert (moved / "write" / "ch01.html").read_text(encoding="utf-8") == "本文"
    assert (moved / "book.json").exists()  # フォルダを books/ に戻せば元どおり
    assert [listed.id for listed in library.books()] == ["残す本"]
    assert library.get("消す本") is None
    assert library.get(".trash") is None
    assert other.root.exists()


def test_move_to_trash_twice_with_the_same_name_keeps_both(tmp_path):
    library = Library(tmp_path)
    first = library.move_to_trash(library.create("本"))
    second = library.move_to_trash(library.create("本"))
    assert first != second
    assert first.exists() and second.exists()


def test_move_to_trash_refuses_a_folder_outside_the_books_folder(tmp_path):
    library = Library(tmp_path / "books")
    outside = Library(tmp_path / "other").create("よその本")
    with pytest.raises(ValueError):
        library.move_to_trash(outside)
    assert outside.root.exists()


def test_rename_changes_only_the_display_name(tmp_path):
    library = Library(tmp_path)
    book = library.create("仮の題")
    renamed = library.rename(book, "  新しい題  ")
    assert renamed.name == "新しい題"
    assert renamed.id == book.id == "仮の題"
    assert renamed.root == book.root
    meta = json.loads(book.paths.meta_path.read_text(encoding="utf-8"))
    assert meta["display_name"] == "新しい題"
    assert meta["name"] == "仮の題"
    assert library.get(book.id).name == "新しい題"


def test_rename_wins_over_the_requirements_title(tmp_path):
    library = Library(tmp_path)
    book = library.create("仮の題")
    IntakeStore(book.paths.requirements_dir).commit({"title": "要件書の題"})
    assert library.get(book.id).name == "要件書の題"
    library.rename(book, "人が付けた名前")
    assert library.get(book.id).name == "人が付けた名前"


def test_rename_refuses_an_empty_name(tmp_path):
    library = Library(tmp_path)
    book = library.create("本")
    with pytest.raises(ValueError):
        library.rename(book, "   ")
    assert "display_name" not in json.loads(book.paths.meta_path.read_text(encoding="utf-8"))


def test_set_publish_slug_writes_book_json_and_the_book_carries_it(tmp_path):
    """公開用の名前（#74）。book.json のほかの値は残す。"""
    library = Library(tmp_path)
    book = library.create("AI/ML 入門")
    assert book.publish_slug == ""
    updated = library.set_publish_slug(book, "ai-ml-intro")
    assert updated.publish_slug == "ai-ml-intro"
    assert updated.to_json()["publish_slug"] == "ai-ml-intro"
    meta = json.loads(book.paths.meta_path.read_text(encoding="utf-8"))
    assert meta["publish_slug"] == "ai-ml-intro"
    assert meta["name"] == "AI/ML 入門"
    assert library.get(book.id).publish_slug == "ai-ml-intro"


def test_the_publish_folder_is_not_a_book(tmp_path):
    library = Library(tmp_path)
    library.create("本")
    (tmp_path / ".publish" / "repo").mkdir(parents=True)
    assert [book.id for book in library.books()] == ["本"]
    assert library.get(".publish") is None
