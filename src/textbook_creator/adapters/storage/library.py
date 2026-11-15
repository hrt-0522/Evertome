"""本の一覧（books/ の下の、book.json があるフォルダ 1 つが 1 冊）。domain/ports.py の BookCatalog。

登録の表は持たない。books/ にフォルダがあれば、それが本。
"""

import os
import re
from pathlib import Path

from textbook_creator.adapters.storage.conversations import IntakeStore
from textbook_creator.common.files import now_iso, read_json, write_json_atomic
from textbook_creator.domain.book import Book
from textbook_creator.domain.layout import BookPaths

# textbook_creator のフォルダの books/（src/textbook_creator/adapters/storage/ から 4 つ上）。
# テストや別の置き場所で試すときは TEXTBOOK_BOOKS_DIR で変える
DEFAULT_BOOKS_DIR = Path(
    os.environ.get("TEXTBOOK_BOOKS_DIR", Path(__file__).resolve().parents[4] / "books")
)


def folder_name(name: str) -> str:
    """題からフォルダ名を作る。日本語はそのまま使い、パスに使えない文字だけを置き換える。"""
    slug = re.sub(r"[\\/:*?\"<>|\s#%]+", "_", name.strip()).strip("_.")
    return slug[:64] or "book"


class Library:
    def __init__(self, books_dir: Path | None = None) -> None:
        self.books_dir = books_dir or DEFAULT_BOOKS_DIR

    def books(self) -> list[Book]:
        if not self.books_dir.exists():
            return []
        books = [self.load(path) for path in sorted(self.books_dir.iterdir())]
        return sorted(
            (book for book in books if book is not None),
            key=lambda book: book.created_at,
            reverse=True,
        )

    def get(self, book_id: str) -> Book | None:
        if "/" in book_id or book_id.startswith("."):
            return None
        return self.load(self.books_dir / book_id)

    @staticmethod
    def load(root: Path) -> Book | None:
        # フォルダでなければ本ではない（Finder の .DS_Store など）。book.json を読む前に見る
        if not root.is_dir():
            return None
        meta = read_json(BookPaths(root).meta_path)
        if not meta:
            return None
        title = (IntakeStore(BookPaths(root).requirements_dir).latest() or {}).get("title")
        return Book(
            id=root.name,
            name=title or meta.get("name") or root.name,
            root=root.resolve(),
            simulate=bool(meta.get("simulate", False)),
            created_at=meta.get("created_at", ""),
        )

    def create(self, name: str, simulate: bool = False) -> Book:
        name = name.strip()
        if not name:
            raise ValueError("題を入れてください")
        root = self.books_dir / folder_name(name)
        if root.exists():
            raise FileExistsError(f"同じ名前のフォルダがもうあります：{root.name}")
        root.mkdir(parents=True)
        write_json_atomic(
            BookPaths(root).meta_path,
            {"name": name, "simulate": simulate, "created_at": now_iso()},
        )
        book = self.load(root)
        assert book is not None
        return book
