"""本の一覧（books/ の下の、book.json があるフォルダ 1 つが 1 冊）。

登録の表は持たない。books/ にフォルダがあれば、それが本。
"""

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from textbook_creator.book.plan.document import plan_documents
from textbook_creator.book.requirements import IntakeStore, IntakeTurnRunner
from textbook_creator.book.requirements.spec import SPEC
from textbook_creator.book.workspace import BookPaths
from textbook_creator.common.files import now_iso, read_json, write_json_atomic

# textbook_creator のフォルダの books/（src/textbook_creator/book/ から 3 つ上）。
# テストや別の置き場所で試すときは TEXTBOOK_BOOKS_DIR で変える
DEFAULT_BOOKS_DIR = Path(
    os.environ.get("TEXTBOOK_BOOKS_DIR", Path(__file__).resolve().parents[3] / "books")
)


@dataclass(frozen=True)
class Book:
    id: str  # フォルダの名前
    name: str  # 画面に出す名前（要件書の題が決まれば、その題）
    root: Path
    simulate: bool  # 作り物のセッションで動かす（利用枠を使わずに画面と流れを試す）
    created_at: str

    @property
    def paths(self) -> BookPaths:
        return BookPaths(self.root)

    def intake_store(self) -> IntakeStore:
        return IntakeStore(self.paths.requirements_dir)

    def intake(self) -> IntakeTurnRunner:
        return IntakeTurnRunner(SPEC, self.intake_store(), simulate=self.simulate)

    def documents(self) -> list[dict[str, Any]]:
        return plan_documents(self.root)

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "root": str(self.root),
            "simulate": self.simulate,
            "created_at": self.created_at,
        }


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
        meta = read_json(BookPaths(root).meta_path)
        if not root.is_dir() or not meta:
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
