"""裏でターンを動かす表（jobs.py）と、ルーターが共通に使う部品（deps.py）。"""

import asyncio
import logging

import pytest
from fastapi import HTTPException

from textbook_creator.adapters.fake.backup import LocalBackupRepositories
from textbook_creator.adapters.storage.library import Library
from textbook_creator.entrypoints.api.deps import ApiContext
from textbook_creator.entrypoints.api.jobs import TurnJobs
from textbook_creator.entrypoints.api.security import RequestGuard
from textbook_creator.entrypoints.bootstrap import (
    make_login,
    make_publisher,
    make_supervisor,
    open_book,
)


def test_a_turn_is_busy_until_it_finishes():
    jobs = TurnJobs("失敗：%s")

    async def scenario() -> list[bool]:
        release = asyncio.Event()
        seen = [jobs.busy("本")]
        await jobs.start("本", release.wait)
        seen.append(jobs.busy("本"))
        release.set()
        await jobs.tasks["本"]
        seen.append(jobs.busy("本"))
        return seen

    assert asyncio.run(scenario()) == [False, True, False]
    assert jobs.error("本") is None


def test_a_failed_turn_keeps_its_error_until_the_next_turn(caplog):
    jobs = TurnJobs("ターンに失敗しました：%s")

    async def fail() -> None:
        raise RuntimeError("壊れた")

    async def succeed() -> None:
        return None

    async def scenario() -> list[str | None]:
        await jobs.start("本", fail)
        await jobs.tasks["本"]
        errors = [jobs.error("本"), jobs.error("ほかの本")]
        await jobs.start("本", succeed)  # 始めたときに、前の失敗を消す
        errors.append(jobs.error("本"))
        await jobs.tasks["本"]
        return errors

    with caplog.at_level(logging.ERROR):
        assert asyncio.run(scenario()) == ["壊れた", None, None]
    assert "ターンに失敗しました：本" in caplog.text


def test_book_or_404_and_services_use_the_catalog_and_open_book(tmp_path):
    library = Library(tmp_path)
    book = library.create("本", book_id="hon")
    opened = []

    def recording_open_book(root):
        opened.append(root)
        return open_book(root)

    context = ApiContext(
        library,
        make_supervisor(library),
        RequestGuard(8765),
        recording_open_book,
        make_publisher(library.books_dir),
        make_login(),
        LocalBackupRepositories(tmp_path / "github"),
    )
    assert context.book_or_404("hon") == book
    with pytest.raises(HTTPException) as raised:
        context.book_or_404("ない本")
    assert (raised.value.status_code, raised.value.detail) == (404, "本がありません：ない本")
    assert context.services(book).paths.root == book.root
    assert opened == [book.root]
    assert context.intake_jobs is not context.chat_jobs
