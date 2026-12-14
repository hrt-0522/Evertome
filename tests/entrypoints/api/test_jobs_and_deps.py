"""仕事を受け付けて列に積むものと動かすワーカー（application/jobs.py。#149・#270）と、ルーターが共通に使う部品（deps.py）。"""

import asyncio

import pytest
from fastapi import HTTPException

from evertome.entrypoints.api.deps import ApiContext
from evertome.entrypoints.api.security import RequestGuard
from evertome.entrypoints.bootstrap import (
    make_delivery,
    make_job_queue,
    make_login,
    make_supervisor,
    open_book,
)
from evertome.generation.adapters.auth.oidc import NoTokenVerifier
from evertome.generation.adapters.fake.backup import LocalBackupRepositories
from evertome.generation.adapters.storage.audit import AuditFile
from evertome.generation.adapters.storage.library import Library
from evertome.generation.application.jobs import JobBoard, JobFinishedError, Worker
from evertome.generation.domain.jobs import Job


def test_a_job_is_recorded_in_the_book_folder_with_its_times(tmp_path):
    """受け付けは API（JobBoard）、動かすのはワーカー（#270）。記録は本の jobs/<ID>.json。"""
    library = Library(tmp_path)
    book = library.create("本", book_id="hon", simulate=True)
    services = open_book(book.root)
    queue = make_job_queue(library.books_dir)

    async def think(book_id, job):
        return None

    job = JobBoard(queue).accept(services, "hon", "intake_turn", {}, ("intake_turn",))
    worker = Worker(queue, lambda book_id: services, {"intake_turn": think}, worker_id="w1")
    asyncio.run(worker.drain())
    recorded = services.jobs.get(job.id)
    assert recorded.state == "succeeded" and recorded.error is None
    assert recorded.started_at and recorded.finished_at
    assert (book.root / "jobs" / f"{job.id}.json").exists()


def test_a_left_record_without_a_queue_entry_can_still_be_canceled(tmp_path):
    library = Library(tmp_path)
    services = open_book(library.create("本", book_id="hon", simulate=True).root)
    board = JobBoard(make_job_queue(library.books_dir))
    left = Job("job-0000000000000001-00000000", "chat_turn", "running", "2026-12-10T00:00:00")
    services.jobs.save(left)
    assert board.cancel(services, left.id).state == "canceled"
    with pytest.raises(JobFinishedError):
        board.cancel(services, left.id)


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
        make_delivery(library.books_dir),
        make_login(),
        LocalBackupRepositories(tmp_path / "github"),
        verifier=NoTokenVerifier(),
        audit=AuditFile(tmp_path),
        jobs=JobBoard(make_job_queue(library.books_dir)),
    )
    assert context.book_or_404("hon") == book
    with pytest.raises(HTTPException) as raised:
        context.book_or_404("ない本")
    assert (raised.value.status_code, raised.value.detail) == (404, "本がありません：ない本")
    assert context.services(book).paths.root == book.root
    assert opened == [book.root]
    assert context.intake_jobs is not context.chat_jobs
