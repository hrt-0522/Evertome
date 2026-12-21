"""本の一覧（books/ の下の、book.json があるフォルダ 1 つが 1 冊）。domain/ports.py の BookCatalog。

登録の表は持たない。books/ にフォルダがあれば、それが本。
消した本は books/.trash/ に移す（名前が「.」で始まり book.json もないので、本としては出ない）。
フォルダ名＝本の ID は英語の識別子（#207）。題からは作らない。ID を移した本は、book.json の
former_ids に前の ID を残し、前の ID でも開けるようにする（画面の古い URL のため）。
"""

import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from evertome.common.environment import setting
from evertome.common.files import now_iso
from evertome.generation.adapters.source_access import validate_sources
from evertome.generation.adapters.storage.book_meta import BookMetaFile
from evertome.generation.adapters.storage.conversations import IntakeStore
from evertome.generation.domain.book import Book, BookMeta, check_book_id
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.models import PRODUCTION_LINEUP, RoleModels, check_lineup
from evertome.generation.domain.sources import Policy

# evertome のフォルダの books/（src/evertome/generation/adapters/storage/ から 5 つ上）。
# テストや別の置き場所で試すときは EVERTOME_BOOKS_DIR で変える
DEFAULT_BOOKS_DIR = Path(setting("BOOKS_DIR") or Path(__file__).resolve().parents[5] / "books")

TRASH_FOLDER = ".trash"
VIRTUAL_ENV_MARKER = "pyvenv.cfg"  # Python の仮想環境のフォルダにあるファイル


def generated_book_id() -> str:
    """英語の名前を決めなかった本（作り物の本）の ID。"""
    return f"book-{uuid.uuid4().hex[:8]}"


class Library:
    validate_sources = staticmethod(validate_sources)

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
        """ID で本を探す。なければ、ID を移した本の前の ID からも探す。

        フォルダ名が大文字・小文字まで同じときだけ、そのフォルダの本とする。Mac の大文字と小文字を
        区別しないファイルシステムでは、books/DevOps を開くと books/devops が開き、id が DevOps
        になってしまうため（#254）。
        """
        if "/" in book_id or book_id.startswith("."):
            return None
        if book_id in self.folder_names():
            book = self.load(self.books_dir / book_id)
            if book is not None:
                return book
        return next((other for other in self.books() if book_id in other.former_ids), None)

    def folder_names(self) -> set[str]:
        """books/ の中の名前（ファイルシステムに書かれたとおりの大文字・小文字）。"""
        if not self.books_dir.is_dir():
            return set()
        return set(os.listdir(self.books_dir))

    def id_taken(self, book_id: str, moving: Path | None = None) -> bool:
        """ID が、本の今の ID か前の ID として使われているか（フォルダがあるだけでも使用中）。

        moving は移そうとしている本のフォルダ。見つかったのがそのフォルダ自身なら、使用中と
        見なさない（Mac の大文字と小文字を区別しないファイルシステムで、DevOps を devops に
        移すとき、books/devops を調べると自分が見つかるため。#217）。
        """
        path = self.books_dir / book_id
        if path.exists() and not (moving is not None and path.samefile(moving)):
            return True
        found = self.get(book_id)
        return found is not None and not (moving is not None and found.root.samefile(moving))

    @staticmethod
    def load(root: Path) -> Book | None:
        # フォルダでなければ本ではない（Finder の .DS_Store など）。book.json を読む前に見る
        if not root.is_dir():
            return None
        meta = BookMetaFile(BookPaths(root).meta_path).read()
        if meta is None:
            return None
        title = (IntakeStore(BookPaths(root).requirements_dir).latest() or {}).get("title")
        # 人が画面で付けた名前（display_name）が最優先。なければ要件書の題、作ったときの名前の順
        return Book(
            id=root.name,
            name=meta.display_name or title or meta.name or root.name,
            root=root.resolve(),
            simulate=meta.simulate,
            created_at=meta.created_at,
            publish_slug=meta.publish_slug,
            former_ids=tuple(meta.former_ids),
            site_frozen=meta.site_frozen,
            experiment=meta.experiment,
            model_lineup=meta.model_lineup,
            model_snapshot=meta.model_snapshot,
            problem_set=meta.problem_set,
        )

    def create(
        self,
        name: str,
        simulate: bool = False,
        book_id: str = "",
        experiment: bool = False,
        model_lineup: str = PRODUCTION_LINEUP,
        model_snapshot: RoleModels | None = None,
        problem_set: str = "",
        sources: Policy | None = None,
    ) -> Book:
        """books/<book_id>/ に本を作る。book_id が空なら book-<8 桁> を付ける。

        モデルの組み合わせは作るときにだけ決める（#521）。本番の本は production だけ。
        """
        check_lineup(model_lineup)
        if model_snapshot and not experiment:
            raise ValueError("実験専用です")
        if not experiment and model_lineup != PRODUCTION_LINEUP:
            raise ValueError("モデルの組み合わせを選べるのは実験の本だけです（ADR 0003）")
        if problem_set and not experiment:
            raise ValueError("問題のセットから作れるのは実験の本だけです")
        name = name.strip()
        if not name:
            raise ValueError("題を入れてください")
        book_id = check_book_id(book_id) if book_id.strip() else generated_book_id()
        if self.id_taken(book_id):
            raise FileExistsError(f"同じ英語の名前の本がもうあります：{book_id}")
        root = self.books_dir / book_id
        root.mkdir(parents=True)
        # 本番の本の book.json には、実験の項目を書かない（既定値で埋めない。BookMeta.to_file）
        experiment_fields: dict[str, Any] = (
            {"experiment": True, "model_lineup": model_lineup} if experiment else {}
        )
        if sources is not None:
            experiment_fields["sources"] = sources
        if model_snapshot:
            experiment_fields["model_snapshot"] = model_snapshot
        if problem_set:
            experiment_fields["problem_set"] = problem_set
        BookMetaFile(BookPaths(root).meta_path).create(
            BookMeta(name=name, simulate=simulate, created_at=now_iso(), **experiment_fields)
        )
        book = self.load(root)
        assert book is not None
        return book

    def rename(self, book: Book, name: str) -> Book:
        """画面に出す名前だけを変える（book.json の display_name）。フォルダ名（ID）は変えない。"""
        name = name.strip()
        if not name:
            raise ValueError("名前を入れてください")
        BookMetaFile(book.paths.meta_path).update(display_name=name)
        renamed = self.load(book.root)
        assert renamed is not None
        return renamed

    def set_publish_slug(self, book: Book, slug: str) -> Book:
        """公開用の名前（book.json の publish_slug。#74）。

        規則とほかの本との重なりは application で確かめる。
        """
        BookMetaFile(book.paths.meta_path).update(publish_slug=slug)
        updated = self.load(book.root)
        assert updated is not None
        return updated

    def change_id(self, book: Book, new_id: str) -> Book:
        """本のフォルダを books/<new_id>/ に移し、前の ID を book.json の former_ids に残す。

        本ごとの git（.git）はフォルダごと動くので、履歴も控えの送り先もそのまま。
        検証役の作業場所（verify/）の Python の仮想環境は、絶対パスを持っていて移すと動かないので
        消す（検証役が次に要るときに作り直す）。動いている本かどうかは application で確かめる。
        """
        new_id = check_book_id(new_id)
        root = book.root.resolve()
        if root.parent != self.books_dir.resolve():
            raise ValueError(f"この本の置き場の本ではありません：{book.root}")
        if new_id == root.name:
            return book
        if self.id_taken(new_id, moving=root):
            raise FileExistsError(f"同じ英語の名前の本がもうあります：{new_id}")
        target = self.books_dir / new_id
        # 一時的な名前を経由して 2 段で移す（大文字と小文字だけが違う名前でも確実に。#217）
        staging = self.books_dir / f".moving-{root.name}-{uuid.uuid4().hex[:8]}"
        root.rename(staging)
        staging.rename(target)
        moved_meta = BookMetaFile(BookPaths(target).meta_path)
        current = moved_meta.read() or BookMeta()
        moved_meta.update(former_ids=[*current.former_ids, root.name])
        remove_virtual_envs(BookPaths(target).verify_dir)
        moved = self.load(target)
        assert moved is not None
        return moved

    def move_to_trash(self, book: Book) -> Path:
        """本のフォルダを books/.trash/<本>-<日時>/ に移す。同じ名前があれば番号を足す。"""
        root = book.root.resolve()
        if root.parent != self.books_dir.resolve():
            raise ValueError(f"この本の置き場の本ではありません：{book.root}")
        trash = self.books_dir / TRASH_FOLDER
        trash.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
        target = trash / f"{root.name}-{stamp}"
        number = 2
        while target.exists():
            target = trash / f"{root.name}-{stamp}-{number}"
            number += 1
        root.rename(target)
        return target


def remove_virtual_envs(folder: Path) -> None:
    """folder の下の Python の仮想環境（pyvenv.cfg があるフォルダ）を消す。"""
    if not folder.is_dir():
        return
    for marker in sorted(folder.rglob(VIRTUAL_ENV_MARKER)):
        if marker.parent.exists():
            shutil.rmtree(marker.parent)
