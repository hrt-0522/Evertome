"""仕事を受け付けて裏で動かし、記録を本のフォルダに残す（#149）。

1 つの本で、同じ「列」（要件定義・チャット）の仕事は 1 つずつ動かす。動いている間に新しい仕事を
受け付けようとすると JobBusyError。同じ Idempotency-Key で送り直された要求には、前に受け付けた
仕事をそのまま返す（利用枠を二度使わない）。

今はサーバーのプロセスの中の asyncio のタスクとして動かす。ワーカーのプロセスに移すのは
別の Issue（仕事の列でつなぐ）。サーバーが落ちたら、途中だった仕事は起動のときに失敗にする。
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field

from textbook_creator.application.services import BookServices
from textbook_creator.common.files import now_iso
from textbook_creator.domain.jobs import INTERRUPTED, Job, JobKind, new_job_id
from textbook_creator.workflow.tracing import Span, Tracer, semconv, span_in_context
from textbook_creator.workflow.tracing.tracer import SpanStatus

logger = logging.getLogger(__name__)

# 仕事の中身。終わったら、何をしたかの一言を返してよい（仕事の summary に残る。#269）
Work = Callable[[], Awaitable[str | None]]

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


@dataclass
class JobRunner:
    """サーバー 1 つぶんの、動いている仕事のタスク。"""

    tasks: dict[str, asyncio.Task] = field(default_factory=dict)

    def active(self, services: BookServices, kinds: Sequence[JobKind]) -> Job | None:
        for job in services.jobs.jobs():
            if job.kind in kinds and job.active:
                return job
        return None

    def latest(self, services: BookServices, kinds: Sequence[JobKind]) -> Job | None:
        return next((job for job in services.jobs.jobs() if job.kind in kinds), None)

    async def start(
        self,
        services: BookServices,
        kind: JobKind,
        work: Work,
        lane: Sequence[JobKind],
        idempotency_key: str | None = None,
    ) -> Job:
        """仕事を受け付けて裏で始める。受け付けた仕事（送り直しなら前の仕事）を返す。"""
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
        )
        services.jobs.save(job)
        self.tasks[job.id] = asyncio.create_task(self.run(services, job, work))
        await asyncio.sleep(0)  # 動き始めるまで待つ（running を記録する）
        return services.jobs.get(job.id) or job

    async def run(self, services: BookServices, job: Job, work: Work) -> None:
        job = job.running(now_iso())
        services.jobs.save(job)
        root = job_root_span(services, job) if job.kind in TRACED_JOBS else None
        status: SpanStatus = "ok"
        summary: str | None = None
        try:
            if root is None:
                summary = await work()
            else:
                with span_in_context(root):
                    summary = await work()
        except asyncio.CancelledError:
            status = "interrupted"
            services.jobs.save(job.finished("canceled", now_iso(), "取り消しました"))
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

    async def cancel(self, services: BookServices, job_id: str) -> Job:
        """動いている仕事を取り消す。もう終わっていれば JobFinishedError。"""
        job = services.jobs.get(job_id)
        if job is None:
            raise KeyError(job_id)
        if not job.active:
            raise JobFinishedError(f"この仕事はもう終わっています（{job.state}）")
        task = self.tasks.get(job_id)
        if task is None:  # このサーバーでは動いていない（記録だけが残っている）
            services.jobs.save(job.finished("canceled", now_iso(), "取り消しました"))
        else:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        return services.jobs.get(job_id) or job


def fail_interrupted(services: BookServices) -> None:
    """サーバーを起こしたとき、前のサーバーで途中だった仕事を失敗にする。"""
    for job in services.jobs.jobs():
        if job.active:
            services.jobs.save(job.finished("failed", now_iso(), INTERRUPTED))
