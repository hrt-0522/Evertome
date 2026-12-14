"""本の一覧（adapters/storage/library.py）。domain の Book を返す。"""

import json
import os
import re

import pytest

from evertome.generation.adapters.storage.conversations import IntakeStore
from evertome.generation.adapters.storage.library import Library
from evertome.generation.domain.book import Book


def test_create_returns_a_domain_book_with_its_meta(tmp_path):
    book = Library(tmp_path).create("  題  ", simulate=True, book_id=" dai ")
    assert isinstance(book, Book)
    assert book.to_json() == {
        "id": "dai",
        "name": "題",
        "root": str((tmp_path / "dai").resolve()),
        "simulate": True,
        "created_at": book.created_at,
        "publish_slug": "",
        "experiment": False,
        "model_lineup": "production",
        "problem_set": "",
    }
    assert book.paths.root == book.root
    meta = json.loads(book.paths.meta_path.read_text(encoding="utf-8"))
    assert meta == {"name": "題", "simulate": True, "created_at": book.created_at}


def test_create_refuses_an_empty_name_and_an_existing_folder(tmp_path):
    library = Library(tmp_path)
    with pytest.raises(ValueError):
        library.create("   ")
    library.create("本", book_id="hon")
    with pytest.raises(FileExistsError):
        library.create("別の題", book_id="hon")


def test_books_lists_only_folders_with_book_json_newest_first(tmp_path):
    library = Library(tmp_path)
    assert Library(tmp_path / "missing").books() == []
    for name, created_at in (("古い", "2000-01-01"), ("新しい", "2001-01-01")):
        book = library.create(name, book_id={"古い": "old", "新しい": "new"}[name])
        meta = json.loads(book.paths.meta_path.read_text(encoding="utf-8"))
        book.paths.meta_path.write_text(json.dumps({**meta, "created_at": created_at}))
    (tmp_path / "ただのフォルダ").mkdir()
    assert [book.id for book in library.books()] == ["new", "old"]


def test_get_refuses_paths_outside_the_books_folder(tmp_path):
    library = Library(tmp_path / "books")
    library.create("本", book_id="hon")
    assert library.get("hon") is not None
    for book_id in ("../books/hon", ".hidden", "missing"):
        assert library.get(book_id) is None
    assert not os.path.exists(tmp_path / "books" / ".hidden")


def test_files_in_the_books_folder_are_not_books(tmp_path):
    """Finder が置く .DS_Store などのファイルがあっても、一覧も取得も落ちない。"""
    library = Library(tmp_path)
    library.create("本", book_id="hon")
    (tmp_path / ".DS_Store").write_bytes(b"\x00\x00\x00\x01Bud1")
    (tmp_path / "メモ.txt").write_text("", encoding="utf-8")
    assert [book.id for book in library.books()] == ["hon"]
    assert library.get("メモ.txt") is None


def test_move_to_trash_moves_the_folder_under_dot_trash_and_keeps_its_contents(tmp_path):
    library = Library(tmp_path)
    book = library.create("消す本", book_id="delete-me")
    other = library.create("残す本", book_id="keep-me")
    (book.root / "write").mkdir()
    (book.root / "write" / "ch01.html").write_text("本文", encoding="utf-8")

    moved = library.move_to_trash(book)

    assert not book.root.exists()
    assert moved.parent == tmp_path / ".trash"
    assert moved.name.startswith("delete-me-")
    assert (moved / "write" / "ch01.html").read_text(encoding="utf-8") == "本文"
    assert (moved / "book.json").exists()  # フォルダを books/ に戻せば元どおり
    assert [listed.id for listed in library.books()] == ["keep-me"]
    assert library.get("delete-me") is None
    assert library.get(".trash") is None
    assert other.root.exists()


def test_move_to_trash_twice_with_the_same_name_keeps_both(tmp_path):
    library = Library(tmp_path)
    first = library.move_to_trash(library.create("本", book_id="hon"))
    second = library.move_to_trash(library.create("本", book_id="hon"))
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
    book = library.create("仮の題", book_id="draft")
    renamed = library.rename(book, "  新しい題  ")
    assert renamed.name == "新しい題"
    assert renamed.id == book.id == "draft"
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
    library.create("本", book_id="hon")
    (tmp_path / ".publish" / "repo").mkdir(parents=True)
    assert [book.id for book in library.books()] == ["hon"]
    assert library.get(".publish") is None


def test_the_folder_is_the_english_id_not_the_title(tmp_path):
    """題（日本語でよい）とフォルダ名（英語の ID）を分ける（#207）。"""
    library = Library(tmp_path)
    book = library.create("LLM 入門", book_id="llm-intro")
    assert book.id == "llm-intro"
    assert book.root == (tmp_path / "llm-intro").resolve()
    assert book.name == "LLM 入門"
    for bad_id in ("LLM_入門", "Upper", "-edge", "with space"):
        with pytest.raises(ValueError):
            library.create("本", book_id=bad_id)
    assert [listed.id for listed in library.books()] == ["llm-intro"]


def test_a_book_without_an_english_name_gets_a_generated_id(tmp_path):
    book = Library(tmp_path).create("作り物の本", simulate=True)
    assert re.fullmatch(r"book-[0-9a-f]{8}", book.id)


def test_change_id_moves_the_folder_and_keeps_the_former_id(tmp_path):
    library = Library(tmp_path)
    book = library.create("LLM 入門", book_id="hon")
    (book.root / ".git").mkdir()
    (book.root / ".git" / "HEAD").write_text("ref: refs/heads/main", encoding="utf-8")
    (book.root / "write").mkdir()
    (book.root / "write" / "ch01.html").write_text("本文", encoding="utf-8")

    moved = library.change_id(book, "llm-intro")

    assert moved.id == "llm-intro"
    assert moved.former_ids == ("hon",)
    assert moved.name == "LLM 入門"
    assert not book.root.exists()
    assert (moved.root / ".git" / "HEAD").exists()  # 本ごとの git もフォルダごと動く
    assert (moved.root / "write" / "ch01.html").read_text(encoding="utf-8") == "本文"
    assert library.get("hon") == moved  # 前の ID（画面の古い URL）でも開ける
    assert [listed.id for listed in library.books()] == ["llm-intro"]


def test_change_id_removes_virtual_envs_under_verify_and_keeps_the_rest(tmp_path):
    """仮想環境は絶対パスを持つので、移すと動かない。検証役が作り直す。"""
    library = Library(tmp_path)
    book = library.create("本", book_id="hon")
    venv = book.paths.verify_dir / "ch06" / "env"
    (venv / "bin").mkdir(parents=True)
    (venv / "pyvenv.cfg").write_text("home = /usr/bin", encoding="utf-8")
    (book.paths.verify_dir / "ch06" / "main.py").write_text("print(1)", encoding="utf-8")

    moved = library.change_id(book, "book-one")

    assert not (moved.paths.verify_dir / "ch06" / "env").exists()
    assert (moved.paths.verify_dir / "ch06" / "main.py").exists()


def test_change_id_refuses_a_bad_or_taken_id_without_moving(tmp_path):
    library = Library(tmp_path)
    book = library.create("本", book_id="hon")
    library.create("別の本", book_id="other")
    moved = library.change_id(library.create("三冊目", book_id="third"), "third-book")
    for bad_id, error in (("LLM_入門", ValueError), ("other", FileExistsError)):
        with pytest.raises(error):
            library.change_id(book, bad_id)
    with pytest.raises(FileExistsError):  # ほかの本の前の ID も使えない（古い URL が迷う）
        library.change_id(book, "third")
    assert book.root.exists()
    assert library.get("third") == moved
    with pytest.raises(FileExistsError):
        library.create("四冊目", book_id="third")


def test_a_name_that_finds_the_moving_book_itself_is_not_taken(tmp_path):
    """Mac の大文字と小文字を区別しないファイルシステムでは、books/devops を調べると自分自身の
    books/DevOps が見つかる。移す本そのものなら重なりと見なさない（#217）。

    ここでは、devops を DevOps と同じフォルダを指す別名（シンボリックリンク）にして再現する。
    移すところ（2 段の名前の変更）は Mac で確かめる（Linux ではリンクの上に名前を変えられない）。
    """
    library = Library(tmp_path)
    created = library.create("DevOps", book_id="hon")
    created.root.rename(tmp_path / "DevOps")
    other = library.create("別の本", book_id="other")
    (tmp_path / "devops").symlink_to(tmp_path / "DevOps", target_is_directory=True)
    book = library.get("DevOps")
    assert book is not None

    assert library.id_taken("devops")  # 新しい本や、ほかの本を移すときは使用中
    assert library.id_taken("devops", moving=other.root)
    assert not library.id_taken("devops", moving=book.root)  # 移す本そのもの
    assert library.id_taken("other", moving=book.root)


def test_change_id_leaves_no_staging_folder(tmp_path):
    library = Library(tmp_path)
    moved = library.change_id(library.create("本", book_id="hon"), "book-one")
    assert [path.name for path in tmp_path.iterdir()] == ["book-one"]
    assert moved.former_ids == ("hon",)


def test_get_with_an_id_that_differs_only_in_case_finds_the_real_id(tmp_path, monkeypatch):
    """Mac の大文字と小文字を区別しないファイルシステムでは、books/DevOps を開くと books/devops が
    開く。名前が大文字・小文字まで同じフォルダだけをその本とし、違えば前の ID から探す（#254）。

    ここでは、DevOps を devops と同じフォルダを指す別名にし、books/ の中の名前の一覧には
    本当のフォルダ名と本だけが出る（Mac と同じ）ようにして再現する。
    """
    library = Library(tmp_path)
    moved = library.change_id(library.create("DevOps", book_id="hon"), "devops")
    meta = json.loads(moved.paths.meta_path.read_text(encoding="utf-8"))
    moved.paths.meta_path.write_text(json.dumps({**meta, "former_ids": ["DevOps"]}))
    (tmp_path / "DevOps").symlink_to(tmp_path / "devops", target_is_directory=True)
    (tmp_path / "LLM-INTRO").symlink_to(tmp_path / "devops", target_is_directory=True)
    real = library.get("devops")
    monkeypatch.setattr(library, "folder_names", lambda: {"devops"})
    monkeypatch.setattr(library, "books", lambda: [real])

    assert library.get("devops").id == "devops"
    assert library.get("DevOps").id == "devops"  # 前の ID から、本当の ID の本
    assert library.get("LLM-INTRO") is None  # 前の ID でもない
