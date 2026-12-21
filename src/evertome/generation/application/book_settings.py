"""本の名前と本ごとの設定（book.json）を、同時に直したときに上書きしない形で読み書きする（#144）。

book.json の中身から印（ETag）を作る。直すときは、読んだときの印を渡してもらい、今の印と違えば
StaleBookError（ほかで直された）で断る。いくつかの設定を一度に直すときは、全部を確かめてから
1 回で書く（途中までだけ変わらない）。
"""

from typing import Any

from evertome.common.etags import StaleError
from evertome.generation.application.books import book_etag, clean_domains
from evertome.generation.application.publishing import check_slug_free
from evertome.generation.application.services import BookServices
from evertome.generation.domain.book import Book
from evertome.generation.domain.ports import BookCatalog
from evertome.generation.domain.sources import Policy


class StaleBookError(StaleError):
    """渡された印が今の book.json と合わない（読んだあとに、ほかで直された）。"""


def check_etag(services: BookServices, expected: str) -> None:
    current = book_etag(services.paths)
    if expected != current:
        raise StaleBookError(
            "この本は、読んだあとにほかで直されました。読み直してから直してください"
        )


def update_settings(
    catalog: BookCatalog,
    services: BookServices,
    book: Book,
    expected_etag: str,
    changes: dict[str, Any],
) -> Book:
    """渡された設定だけを変える。changes の値が None の項目は変えない。

    印が合わなければ StaleBookError、書き方の誤りは ValueError、公開用の名前がほかの本と重なれば
    SlugTakenError（どれも何も変えていない）。
    """
    check_etag(services, expected_etag)
    updates: dict[str, Any] = {}
    if changes.get("verify_code") is not None:
        updates["verify_code"] = bool(changes["verify_code"])
    if changes.get("auto_revise") is not None:
        updates["auto_revise"] = bool(changes["auto_revise"])
    if changes.get("verify_domains") is not None:
        updates["verify_domains"] = clean_domains(changes["verify_domains"])
    if changes.get("publish_slug") is not None:
        updates["publish_slug"] = check_slug_free(catalog, changes["publish_slug"], book.id)
    if "sources" in changes:
        updates["sources"] = Policy.model_validate(changes["sources"])
    if updates:
        services.meta.update(**updates)
    if "sources" in updates:
        with services.lock.hold():
            progress = services.progress.progress()
            if progress:
                for chapter in [*progress.chapters, progress.cover]:
                    chapter.status = "todo"
                services.progress.save_progress(progress)
    updated = catalog.get(book.id)
    assert updated is not None
    return updated


def rename(
    catalog: BookCatalog, services: BookServices, book: Book, expected_etag: str, name: str
) -> Book:
    """画面に出す名前を変える。印が合わなければ StaleBookError、空なら ValueError。"""
    check_etag(services, expected_etag)
    return catalog.rename(book, name)
