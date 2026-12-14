"""本ごとの仕事の「列」（要件定義・チャットなど）。ルーターはこれで仕事を受け付け、待っているか動いて
いるかを見る（#149）。

仕事そのもの（受け付け・記録・取り消し）は application/jobs.py の JobBoard、動かすのはワーカー
（entrypoints/worker.py。#270）。列は、どの種類の仕事を
同じ本で 1 つずつ動かすかを決める。
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from fastapi import Response

from evertome.entrypoints.api.schemas.jobs import JobInfo
from evertome.generation.application.jobs import JobBoard
from evertome.generation.application.services import BookServices
from evertome.generation.domain.jobs import Job, JobKind


@dataclass
class JobLane:
    board: JobBoard
    kinds: tuple[JobKind, ...]  # この列に並ぶ仕事の種類（どれかが待つか動いていれば、次は断る）
    services_of: Callable[[str], BookServices]

    def busy(self, book_id: str) -> bool:
        return self.board.active(self.services_of(book_id), self.kinds) is not None

    def error(self, book_id: str) -> str | None:
        """この列の最後の仕事が失敗していれば、その理由（次の仕事を始めると消える）。"""
        latest = self.board.latest(self.services_of(book_id), self.kinds)
        return latest.error if latest is not None and latest.state == "failed" else None

    def start(
        self,
        book_id: str,
        kind: JobKind,
        params: Mapping[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> Job:
        """仕事を受け付けて列に積む（動かすのはワーカー。#270）。params は手順に渡す値。"""
        return self.board.accept(
            self.services_of(book_id),
            book_id,
            kind,
            params or {},
            lane=self.kinds,
            idempotency_key=idempotency_key,
        )


def accepted(job: Job, book_id: str, response: Response) -> JobInfo:
    """受け付けた仕事を返す（202 と Location: /api/v1/jobs/{id}。#149・#269）。"""
    info = JobInfo.of_job(job, book_id)
    response.headers["Location"] = info.location
    return info
