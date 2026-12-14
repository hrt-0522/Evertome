"""仕事を受け付けて列に積み（JobBoard）、ワーカーが取り出して動かす（Worker）。記録は本のフォルダ。

1 つの本で、同じ「列」（要件定義・チャットなど）の仕事は 1 つずつ動かす。待っているか動いている
間に新しい仕事を受け付けようとすると JobBusyError。同じ Idempotency-Key で送り直された要求には、
前に受け付けた仕事をそのまま返す（利用枠を二度使わない。#149）。

API は受け付けて記録し、仕事の列（domain/ports.py の JobQueue）に積むだけ。動かすのは別の
プロセスのワーカー（`evertome worker`）で、API を起こし直しても動いている仕事は止まらない（#270）。
取り消しはワーカーに頼む。止まったワーカーが借りていた仕事は、ほかのワーカーが借りる期限の
切れたところで失敗にする。
"""

import asyncio
import logging
import os
import socket
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from evertome.common.files import now_iso
from evertome.contracts import telemetry as semconv
from evertome.contracts.telemetry import SpanStatus
from evertome.generation.application.services import BookServices
from evertome.generation.domain.jobs import WORKER_STOPPED, Claim, Job, JobKind, new_job_id
from evertome.generation.domain.ports import JobQueue
from evertome.workflow.tracing import Span, Tracer, span_in_context

logger = logging.getLogger(__name__)

# 仕事の種類ごとの手順（ワーカーが動かす）。本の ID と仕事を受け取り、終わったら何をしたかの一言を
# 返してよい（仕事の summary に残る。#269）。仕事の中身の値は job.params（#270）
Handler = Callable[[str, Job], Awaitable[str | None]]
CANCELED = "取り消しました"
# ワーカーが動いている印の期限。これより長く印のないワーカーの仕事は、止まったものとみなす
LEASE_SECONDS = 60.0

__all__ = ["WORKER_STOPPED"]

# 1 回のやり取りを 1 つのトレースにする仕事（#376、ADR 0061）。置き場は仕事の記録の隣
# （books/<本>/jobs/<仕事>/spans.jsonl）で、同じスパンを OpenTelemetry にも出す
TRACED_JOBS: frozenset[JobKind] = frozenset({"intake_turn", "chat_turn"})
BOOK_ID = "textbook.book.id"
JOB_ID = "textbook.job.id"
JOB_KIND = "textbook.job.kind"


def job_root_span(services: BookServices, job: Job) -> Span:
    """仕事のトレースの頭のスパン（仕事の単位。#348 と同じ印を付ける）。"""
    tracer = Tracer(services.paths.jobs_dir / job.id, job.id)
    return tracer.start_span(
        f"{semconv.OPERATION_WORKFLOW} {job.kind}",
        semconv.KIND_GRAPH,
        attributes={
            semconv.OPERATION_NAME: semconv.OPERATION_WORKFLOW,
            semconv.TRACE_UNIT: job.kind,
            BOOK_ID: services.paths.root.name,
            JOB_ID: job.id,
            JOB_KIND: job.kind,
        },
        new_trace=True,
    )


class JobBusyError(Exception):
    """同じ列の仕事が、まだ動いている。"""

    def __init__(self, job: Job) -> None:
        super().__init__(f"前の仕事がまだ動いています：{job.id}")
        self.job = job


class JobFinishedError(Exception):
    """もう終わった仕事は取り消せない。"""


def default_worker_id() -> str:
    """ワーカーの名前（マシンの名前とプロセス番号。ファイルの名前に使える字だけ）。"""
    host = "".join(
        char if char.isalnum() or char in "-_." else "-" for char in socket.gethostname()
    )
    return f"{host}-{os.getpid()}"


def find_active(services: BookServices, kinds: Sequence[JobKind]) -> Job | None:
    for job in services.jobs.jobs():
        if job.kind in kinds and job.active:
            return job
    return None


@dataclass
class JobBoard:
    """API の側：仕事を受け付けて記録し、列に積む。取り消しを頼む。仕事は動かさない。"""

    queue: JobQueue
    # 同じプロセスのワーカーを起こす（画面のサーバーの中でワーカーも動かすとき。なければ何もしない）
    wake: Callable[[], None] = lambda: None

    def active(self, services: BookServices, kinds: Sequence[JobKind]) -> Job | None:
        return find_active(services, kinds)

    def latest(self, services: BookServices, kinds: Sequence[JobKind]) -> Job | None:
        return next((job for job in services.jobs.jobs() if job.kind in kinds), None)

    def accept(
        self,
        services: BookServices,
        book_id: str,
        kind: JobKind,
        params: Mapping[str, Any],
        lane: Sequence[JobKind],
        idempotency_key: str | None = None,
    ) -> Job:
        """仕事を受け付けて列に積む。受け付けた仕事（送り直しなら前の仕事）を返す。"""
        if idempotency_key:
            for job in services.jobs.jobs():
                if job.idempotency_key == idempotency_key and job.kind == kind:
                    return job
        running = self.active(services, lane)
        if running is not None:
            raise JobBusyError(running)
        job = Job(
            id=new_job_id(),
            kind=kind,
            state="queued",
            accepted_at=now_iso(),
            idempotency_key=idempotency_key,
            params=dict(params),
        )
        services.jobs.save(job)
        self.queue.enqueue(book_id, job.id)
        self.wake()
        return job

    def cancel(self, services: BookServices, job_id: str) -> Job:
        """仕事を取り消す。待っていればすぐ取り消し、動いていればワーカーに頼む（記録は動いたまま）。

        もう終わっていれば JobFinishedError、なければ KeyError。
        """
        job = services.jobs.get(job_id)
        if job is None:
            raise KeyError(job_id)
        if not job.active:
            raise JobFinishedError(f"この仕事はもう終わっています（{job.state}）")
        borrowed = any(claim.job_id == job_id for claim in self.queue.claims())
        if self.queue.withdraw(job_id) or not borrowed:  # 待っていたか、記録だけが残っていた
            canceled = job.finished("canceled", now_iso(), CANCELED)
            services.jobs.save(canceled)
            return canceled
        self.queue.request_cancel(job_id)
        self.wake()
        return job


@dataclass
class Worker:
    """ワーカーの側：列から仕事を借りて、種類ごとの手順で動かし、結果を記録する。"""

    queue: JobQueue
    services_of: Callable[[str], BookServices]
    handlers: Mapping[JobKind, Handler]
    worker_id: str = field(default_factory=default_worker_id)
    clock: Callable[[], float] = time.time
    lease_seconds: float = LEASE_SECONDS
    # 手の空いたときに、自分から止まるか（道具を更新して、古いコードで動いているときなど）
    stop_when_idle: Callable[[], bool] = lambda: False
    tasks: dict[str, asyncio.Task] = field(default_factory=dict)

    async def tick(self) -> None:
        """1 回り：動いている印を打ち、止まったワーカーの仕事を片づけ、取り消しを見て、借りる。"""
        self.queue.beat(self.worker_id, self.clock())
        self.fail_orphans()
        for job_id, task in list(self.tasks.items()):
            if self.queue.cancel_requested(job_id):
                task.cancel()
        while (claim := self.queue.claim(self.worker_id)) is not None:
            self.start(claim)
        await asyncio.sleep(0)  # 始めた仕事が running を記録するまで待つ

    def start(self, claim: Claim) -> None:
        try:
            services = self.services_of(claim.book_id)
        except Exception:  # 本が消えた
            logger.warning("仕事の本がありません：%s（%s）", claim.job_id, claim.book_id)
            self.queue.release(claim.job_id)
            return
        job = services.jobs.get(claim.job_id)
        if job is None or not job.active:
            self.queue.release(claim.job_id)
            return
        self.tasks[job.id] = asyncio.create_task(self.run(services, claim.book_id, job))

    def fail_orphans(self) -> None:
        """借りる期限の切れたワーカーが借りていた仕事を、失敗にして列から外す。"""
        alive = set(self.queue.alive_workers(self.clock(), self.lease_seconds)) | {self.worker_id}
        for claim in self.queue.claims():
            if claim.worker_id in alive:
                continue
            try:
                services = self.services_of(claim.book_id)
            except Exception:
                services = None
            job = services.jobs.get(claim.job_id) if services is not None else None
            if services is not None and job is not None and job.active:
                services.jobs.save(job.finished("failed", now_iso(), WORKER_STOPPED))
            self.queue.release(claim.job_id)

    async def run(self, services: BookServices, book_id: str, job: Job) -> None:
        job = job.running(now_iso())
        services.jobs.save(job)
        root = job_root_span(services, job) if job.kind in TRACED_JOBS else None
        status: SpanStatus = "ok"
        summary: str | None = None
        try:
            handler = self.handlers.get(job.kind)
            if handler is None:
                raise LookupError(f"このワーカーは {job.kind} の仕事を動かせません")
            if root is None:
                summary = await handler(book_id, job)
            else:
                with span_in_context(root):
                    summary = await handler(book_id, job)
        except asyncio.CancelledError:
            status = "interrupted"
            if self.queue.cancel_requested(job.id):
                services.jobs.save(job.finished("canceled", now_iso(), CANCELED))
            else:  # ワーカーが止まる
                services.jobs.save(job.finished("failed", now_iso(), WORKER_STOPPED))
            raise
        except Exception as error:
            status = "error"
            logger.exception("仕事に失敗しました：%s（%s）", job.id, job.kind)
            services.jobs.save(job.finished("failed", now_iso(), str(error)))
        else:
            services.jobs.save(job.finished("succeeded", now_iso(), summary=summary))
        finally:
            if root is not None:
                root.end(status)
            self.tasks.pop(job.id, None)
            self.queue.release(job.id)

    async def drain(self) -> None:
        """待っている仕事がなくなり、動いている仕事が終わるまで回す。

        テストと、1 回だけ動かすときに使う。
        """
        while True:
            await self.tick()
            if not self.tasks and not self.queue.pending():
                return
            if self.tasks:
                await asyncio.wait(list(self.tasks.values()), timeout=0.05)

    async def run_forever(
        self, poll_seconds: float = 0.5, wake: asyncio.Event | None = None
    ) -> None:
        """止められるか、手の空いたときに stop_when_idle が真になるまで回す。

        wake が立てば、待たずに次の回りに入る。止められたときは、動いている仕事を止める（その仕事は
        失敗になる）。手が空いて止まるときは、借りている仕事がないので何も失わない。
        """
        wake = wake or asyncio.Event()
        try:
            while True:
                if not self.tasks and self.stop_when_idle():
                    logger.info("ワーカーを止めます（手が空いていて、止まる条件を満たした）")
                    return
                try:
                    await self.tick()
                except Exception:
                    logger.exception("ワーカーの回りで失敗しました")
                wake.clear()
                try:
                    await asyncio.wait_for(wake.wait(), timeout=poll_seconds)
                except TimeoutError:
                    pass
        finally:
            tasks = list(self.tasks.values())
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
