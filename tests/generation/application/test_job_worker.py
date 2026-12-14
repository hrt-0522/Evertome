"""仕事を列でワーカーに渡す（#270）：API は受け付けて列に積むだけ、ワーカーが取り出して動かす。

列は本の置き場の .server/queue/ のファイル（adapters/storage/job_queue.py）。API とワーカーは
別のプロセスでも、同じ列のファイルを見ればつながる。
"""

import asyncio

import pytest

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.job_queue import FileJobQueue
from evertome.generation.adapters.storage.library import Library
from evertome.generation.application.jobs import (
    WORKER_STOPPED,
    JobBoard,
    JobBusyError,
    JobFinishedError,
    Worker,
)

LANE = ("chat_turn",)


@pytest.fixture
def services(tmp_path):
    return open_book(Library(tmp_path / "books").create("本", book_id="hon", simulate=True).root)


@pytest.fixture
def queue(tmp_path):
    return FileJobQueue(tmp_path / "books" / ".server" / "queue")


def make_worker(queue, services, handlers, worker_id="w1", clock=None):
    return Worker(
        queue,
        services_of=lambda book_id: services,
        handlers=handlers,
        worker_id=worker_id,
        **({"clock": clock} if clock else {}),
    )


def test_the_api_only_queues_and_the_worker_runs_the_job(services, queue):
    seen = []

    async def answer(book_id, job):
        seen.append((book_id, job.params))
        return "答えました"

    board = JobBoard(queue)
    job = board.accept(services, "hon", "chat_turn", {"text": "やあ"}, LANE)
    assert (job.state, job.params) == ("queued", {"text": "やあ"})
    assert seen == []  # API の側では動かさない
    with pytest.raises(JobBusyError):  # 同じ列の仕事が待っている
        board.accept(services, "hon", "chat_turn", {}, LANE)

    asyncio.run(make_worker(queue, services, {"chat_turn": answer}).drain())
    saved = services.jobs.get(job.id)
    assert (saved.state, saved.summary) == ("succeeded", "答えました")
    assert seen == [("hon", {"text": "やあ"})]
    assert queue.pending() == [] and queue.claims() == []


def test_a_resent_key_returns_the_job_already_accepted(services, queue):
    board = JobBoard(queue)
    first = board.accept(services, "hon", "chat_turn", {}, LANE, idempotency_key="k1")
    again = board.accept(services, "hon", "chat_turn", {}, LANE, idempotency_key="k1")
    assert again.id == first.id and len(queue.pending()) == 1


def test_a_failing_job_keeps_its_error(services, queue):
    async def broken(book_id, job):
        raise RuntimeError("壊れた")

    job = JobBoard(queue).accept(services, "hon", "chat_turn", {}, LANE)
    asyncio.run(make_worker(queue, services, {"chat_turn": broken}).drain())
    saved = services.jobs.get(job.id)
    assert (saved.state, saved.error) == ("failed", "壊れた")


def test_a_queued_job_is_canceled_without_running(services, queue):
    ran = []

    async def answer(book_id, job):
        ran.append(job.id)

    board = JobBoard(queue)
    job = board.accept(services, "hon", "chat_turn", {}, LANE)
    assert board.cancel(services, job.id).state == "canceled"
    asyncio.run(make_worker(queue, services, {"chat_turn": answer}).drain())
    assert ran == [] and services.jobs.get(job.id).state == "canceled"
    with pytest.raises(JobFinishedError):
        board.cancel(services, job.id)


def test_a_running_job_is_canceled_by_the_worker(services, queue):
    async def slow(book_id, job):
        await asyncio.sleep(30)

    board = JobBoard(queue)
    job = board.accept(services, "hon", "chat_turn", {}, LANE)
    worker = make_worker(queue, services, {"chat_turn": slow})

    async def scenario():
        await worker.tick()  # 取り出して動かし始める
        await asyncio.sleep(0)
        assert services.jobs.get(job.id).state == "running"
        assert board.cancel(services, job.id).state == "running"  # 取り消しはワーカーに頼む
        await worker.drain()

    asyncio.run(scenario())
    saved = services.jobs.get(job.id)
    assert (saved.state, saved.error) == ("canceled", "取り消しました")


def test_only_one_worker_takes_a_job(services, queue):
    runs = []

    async def answer(book_id, job):
        runs.append(job.id)

    JobBoard(queue).accept(services, "hon", "chat_turn", {}, LANE)
    first = make_worker(queue, services, {"chat_turn": answer}, worker_id="w1")
    second = make_worker(queue, services, {"chat_turn": answer}, worker_id="w2")

    async def scenario():
        await asyncio.gather(first.tick(), second.tick())
        await asyncio.gather(first.drain(), second.drain())

    asyncio.run(scenario())
    assert len(runs) == 1


def test_jobs_left_by_a_stopped_worker_fail_when_its_lease_runs_out(services, queue):
    now = [1000.0]
    job = JobBoard(queue).accept(services, "hon", "chat_turn", {}, LANE)
    assert queue.claim("gone") is not None  # 取り出したワーカーが、そのまま止まった
    services.jobs.save(services.jobs.get(job.id).running("2026-12-12T00:00:00Z"))
    queue.beat("gone", now[0])

    watcher = make_worker(queue, services, {}, worker_id="w2", clock=lambda: now[0])
    asyncio.run(watcher.tick())
    assert services.jobs.get(job.id).state == "running"  # まだ借りている間は待つ

    now[0] += 120
    asyncio.run(watcher.tick())
    saved = services.jobs.get(job.id)
    assert (saved.state, saved.error) == ("failed", WORKER_STOPPED)
    assert queue.claims() == []


def test_a_kind_the_worker_cannot_run_fails(services, queue):
    job = JobBoard(queue).accept(services, "hon", "chat_turn", {}, LANE)
    asyncio.run(make_worker(queue, services, {}).drain())
    saved = services.jobs.get(job.id)
    assert saved.state == "failed" and "chat_turn" in (saved.error or "")


def test_workers_beat_so_others_can_see_they_run(queue):
    queue.beat("w1", 100.0)
    assert queue.alive_workers(now=110.0, lease_seconds=60) == ["w1"]
    assert queue.alive_workers(now=200.0, lease_seconds=60) == []
