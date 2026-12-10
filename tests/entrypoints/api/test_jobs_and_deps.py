"""仕事を受け付けて裏で動かすもの（application/jobs.py。#149）と、ルーターが共通に使う部品（deps.py）。"""

import asyncio
import logging

import pytest
from fastapi import HTTPException

from textbook_creator.adapters.fake.backup import LocalBackupRepositories
from textbook_creator.adapters.storage.api_keys import ApiKeyFile, AuditFile
from textbook_creator.adapters.storage.library import Library
from textbook_creator.application.api_keys import ApiKeys
from textbook_creator.application.jobs import (
    JobBusyError,
    JobFinishedError,
    JobRunner,
    fail_interrupted,
)
from textbook_creator.domain.jobs import INTERRUPTED, Job
from textbook_creator.entrypoints.api.deps import ApiContext
from textbook_creator.entrypoints.api.security import RequestGuard
from textbook_creator.entrypoints.bootstrap import (
    make_login,
    make_publisher,
    make_supervisor,
    open_book,
)


def test_a_job_is_recorded_and_busy_until_it_finishes(tmp_path):
    library = Library(tmp_path)
    book = library.create("本", book_id="hon", simulate=True)
    services = open_book(book.root)
    runner = JobRunner()
    lane = ("intake_turn", "requirements_assessment")

    async def scenario():
        release = asyncio.Event()
        job = await runner.start(services, "intake_turn", release.wait, lane=lane)
        seen = [services.jobs.get(job.id).state]
        with pytest.raises(JobBusyError):  # 同じ列の仕事は 1 つずつ
            await runner.start(services, "requirements_assessment", release.wait, lane=lane)
        release.set()
        await runner.tasks[job.id]
        seen.append(services.jobs.get(job.id).state)
        return job, seen

    job, seen = asyncio.run(scenario())
    assert seen == ["running", "succeeded"]
    recorded = services.jobs.get(job.id)
    assert recorded.started_at and recorded.finished_at and recorded.error is None
    assert (book.root / "jobs" / f"{job.id}.json").exists()


def test_a_failed_job_keeps_its_error_and_a_resent_key_returns_the_same_job(tmp_path, caplog):
    library = Library(tmp_path)
    services = open_book(library.create("本", book_id="hon", simulate=True).root)
    runner = JobRunner()
    calls = []

    async def fail() -> None:
        calls.append("fail")
        raise RuntimeError("壊れた")

    async def scenario():
        first = await runner.start(services, "chat_turn", fail, ("chat_turn",), "key-0001")
        await asyncio.gather(*runner.tasks.values(), return_exceptions=True)
        again = await runner.start(services, "chat_turn", fail, ("chat_turn",), "key-0001")
        return first, again

    with caplog.at_level(logging.ERROR):
        first, again = asyncio.run(scenario())
    assert again.id == first.id and calls == ["fail"]  # 送り直しでは二度動かさない
    assert (services.jobs.get(first.id).state, services.jobs.get(first.id).error) == (
        "failed",
        "壊れた",
    )
    assert "仕事に失敗しました" in caplog.text


def test_cancel_and_jobs_left_by_a_crashed_server(tmp_path):
    library = Library(tmp_path)
    services = open_book(library.create("本", book_id="hon", simulate=True).root)
    runner = JobRunner()

    async def scenario():
        job = await runner.start(services, "intake_turn", asyncio.Event().wait, ("intake_turn",))
        canceled = await runner.cancel(services, job.id)
        with pytest.raises(JobFinishedError):
            await runner.cancel(services, job.id)
        return canceled

    assert asyncio.run(scenario()).state == "canceled"
    left = Job("job-0000000000000001-00000000", "chat_turn", "running", "2026-12-10T00:00:00")
    services.jobs.save(left)
    fail_interrupted(services)
    assert services.jobs.get(left.id).state == "failed"
    assert services.jobs.get(left.id).error == INTERRUPTED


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
        keys=ApiKeys(ApiKeyFile(tmp_path)),
        audit=AuditFile(tmp_path),
    )
    assert context.book_or_404("hon") == book
    with pytest.raises(HTTPException) as raised:
        context.book_or_404("ない本")
    assert (raised.value.status_code, raised.value.detail) == (404, "本がありません：ない本")
    assert context.services(book).paths.root == book.root
    assert opened == [book.root]
    assert context.intake_jobs is not context.chat_jobs
