"""本の名前と本ごとの設定（book.json）を、同時に直したときに上書きしない形で読み書きする（#144）。

book.json の中身から印（ETag）を作る。直すときは、読んだときの印を渡してもらい、今の印と違えば
StaleBookError（ほかで直された）で断る。いくつかの設定を一度に直すときは、全部を確かめてから
1 回で書く（途中までだけ変わらない）。
"""

from typing import Any

from textbook_creator.application.books import book_etag, clean_domains
from textbook_creator.application.etags import StaleError
from textbook_creator.application.publishing import check_slug_free
from textbook_creator.application.services import BookServices
from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.domain.book import Book
from textbook_creator.domain.ports import BookCatalog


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
    if updates:
        meta = read_json(services.paths.meta_path) or {}
        write_json_atomic(services.paths.meta_path, {**meta, **updates})
    updated = catalog.get(book.id)
    assert updated is not None
    return updated


def rename(
    catalog: BookCatalog, services: BookServices, book: Book, expected_etag: str, name: str
) -> Book:
    """画面に出す名前を変える。印が合わなければ StaleBookError、空なら ValueError。"""
    check_etag(services, expected_etag)
    return catalog.rename(book, name)
