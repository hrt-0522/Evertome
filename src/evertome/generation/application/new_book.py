"""新しい本を作る手順（#100）：本のフォルダを作り、公開用の名前を決め、控えのリポジトリを用意する。

本の一生の流れ（作る → 控えのリポジトリ → 区切りごとに控えへ送る → テスト公開 → 公開）の
入り口。控えのリポジトリまでを、ここで手を使わずにつなぐ。
- 英語の名前は、本の ID（books/ の下のフォルダ名。#207）・公開用の名前（URL のフォルダ名）・
  控えのリポジトリの名前（book-<名前>）に使う。題（日本語でよい）とは分ける
- 名前の規則と、ほかの本との重なりは、フォルダを作る前に確かめる（半端な本を残さない）
- 作り物の本は、名前がなくてもよく（ID は book-<8 桁>）、控えのリポジトリも作らない
- 控えのリポジトリを作れなくても、本は作る（理由を返し、あとでバージョンの記録の画面から作り直せる）
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from evertome.generation.application.publishing import check_slug_free
from evertome.generation.application.services import BookServices
from evertome.generation.application.versioning import create_backup_repository
from evertome.generation.domain.book import Book
from evertome.generation.domain.ports import BackupRepositories, BookCatalog
from evertome.generation.domain.sources import Policy
from evertome.generation.domain.versioning import BackupRepositoryError, VersioningError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class NewBook:
    book: Book
    backup_error: str | None = (
        None  # 控えのリポジトリを作れなかった理由（作れたか、作らないなら None）
    )


def create_book(
    catalog: BookCatalog,
    open_book: Callable[[Path], BookServices],
    repositories: BackupRepositories,
    name: str,
    slug: str,
    simulate: bool = False,
    experiment: bool = False,
    model_lineup: str = "production",
    sources: Policy | None = None,
) -> NewBook:
    """本を作る。名前が規則に合わなければ ValueError、ほかの本と重なれば SlugTakenError か
    FileExistsError（どちらもフォルダを作る前に断る）。"""
    slug = slug.strip()
    if slug or not simulate:
        slug = check_slug_free(catalog, slug)
    book = catalog.create(
        name,
        simulate,
        book_id=slug,
        experiment=experiment,
        model_lineup=model_lineup,
        sources=sources,
    )
    if slug:
        book = catalog.set_publish_slug(book, slug)
    if simulate:
        return NewBook(book)
    try:
        create_backup_repository(open_book(book.root), repositories, slug)
    except (BackupRepositoryError, VersioningError, ValueError) as error:
        logger.warning("控えのリポジトリを用意できませんでした（%s）：%s", book.id, error)
        return NewBook(book, str(error))
    return NewBook(book)
