"""本ごとの仕事の「列」（要件定義・チャット）。ルーターはこれで仕事を始め、動いているかを見る（#149）。

仕事そのもの（受け付け・記録・取り消し）は application/jobs.py の JobRunner。列は、どの種類の仕事を
同じ本で 1 つずつ動かすかを決める。
"""

from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Response

from textbook_creator.application.jobs import JobRunner, Work
from textbook_creator.application.services import BookServices
from textbook_creator.domain.jobs import Job, JobKind
from textbook_creator.entrypoints.api.schemas.jobs import JobInfo


@dataclass
class JobLane:
    runner: JobRunner
    kinds: tuple[JobKind, ...]  # この列に並ぶ仕事の種類（どれかが動いていれば、次は断る）
    services_of: Callable[[str], BookServices]

    def busy(self, book_id: str) -> bool:
        return self.runner.active(self.services_of(book_id), self.kinds) is not None

    def error(self, book_id: str) -> str | None:
        """この列の最後の仕事が失敗していれば、その理由（次の仕事を始めると消える）。"""
        latest = self.runner.latest(self.services_of(book_id), self.kinds)
        return latest.error if latest is not None and latest.state == "failed" else None

    async def start(
        self,
        book_id: str,
        work: Work,
        kind: JobKind | None = None,
        idempotency_key: str | None = None,
    ) -> Job:
        return await self.runner.start(
            self.services_of(book_id),
            kind or self.kinds[0],
            work,
            lane=self.kinds,
            idempotency_key=idempotency_key,
        )


def accepted(job: Job, book_id: str, response: Response) -> JobInfo:
    """受け付けた仕事を返す（202 と Location: /api/v1/jobs/{id}。#149・#269）。"""
    info = JobInfo.of_job(job, book_id)
    response.headers["Location"] = info.location
    return info
