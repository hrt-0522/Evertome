"""要件書の下書きと確定したバージョンを、入口から読み書きする（#145）。

下書きは人とエージェントの両方が書き換えるので、印（ETag）を付ける。人が直すときと確定するときは、
読んだときの印を受け取り、今の下書きと違えば StaleError で断る（エージェントのターンで書き換わった
下書きを、見ないまま上書き・確定しない）。
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from textbook_creator.application import books
from textbook_creator.application.etags import check_etag, etag_of_json
from textbook_creator.application.services import BookServices
from textbook_creator.common.files import read_json
from textbook_creator.domain.ports import BookCatalog

STALE_DRAFT = "要件書の下書きは、読んだあとに書き換わりました。読み直してから直してください"


class VersionMissingError(KeyError):
    """その番号のバージョンがない。"""


def draft_etag(services: BookServices) -> str:
    return etag_of_json(services.intake.draft())


def intake_state(services: BookServices, simulate: bool) -> dict[str, Any]:
    """要件定義の今の状態に、下書きの印を足したもの。"""
    state = books.intake(services, simulate).start().to_json()
    state["versions"] = version_list(services)  # 置き場のパスは入口に出さない
    state["draft_etag"] = draft_etag(services)
    return state


def edit_draft(
    services: BookServices, simulate: bool, expected_etag: str, draft: dict[str, Any]
) -> None:
    check_etag(expected_etag, draft_etag(services), STALE_DRAFT)
    books.intake(services, simulate).edit_draft(draft)


def commit(services: BookServices, simulate: bool, expected_etag: str) -> dict[str, Any]:
    """読んだときの下書きのまま確定する。検査を通っていなければ ValueError。"""
    check_etag(expected_etag, draft_etag(services), STALE_DRAFT)
    return books.commit_requirements(services, simulate)


def version_list(services: BookServices) -> list[dict[str, Any]]:
    """確定したバージョン（古い順）。置き場のパスは入口に出さない。"""
    return [
        {"number": version.number, "committed_at": version.committed_at}
        for version in services.intake.versions()
    ]


def version_content(services: BookServices, number: int) -> dict[str, Any]:
    for version in services.intake.versions():
        if version.number == number:
            data = read_json(version.path) or {}
            return {
                "number": version.number,
                "committed_at": version.committed_at,
                "requirements": data.get("requirements") or {},
            }
    raise VersionMissingError(number)


def latest_of_every_book(
    catalog: BookCatalog, open_book: Callable[[Path], BookServices]
) -> list[dict[str, Any]]:
    """確定した要件書がある本ごとの、いちばん新しいバージョン（作り物の本は除く。並びは本の一覧と同じ）。"""
    found = []
    for book in catalog.books():
        if book.simulate:
            continue
        versions = open_book(book.root).intake.versions()
        if versions:
            found.append(
                {
                    "book_id": book.id,
                    "book_name": book.name,
                    "number": versions[-1].number,
                    "committed_at": versions[-1].committed_at,
                }
            )
    return found
