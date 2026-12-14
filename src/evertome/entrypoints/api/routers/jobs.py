"""仕事（長い処理）を読む・取り消す（#149）。型は schemas/jobs.py。"""

import asyncio
import time
from typing import Annotated

from fastapi import APIRouter, Path, Query
from starlette.convertors import Convertor, register_url_convertor

from evertome.entrypoints.api.deps import ApiContext, Context
from evertome.entrypoints.api.pagination import DEFAULT_LIMIT, Cursor, Limit, paginate
from evertome.entrypoints.api.problems import ApiProblem
from evertome.entrypoints.api.schemas.jobs import JobInfo, JobPage
from evertome.generation.application.jobs import JobFinishedError
from evertome.generation.domain.book import Book
from evertome.generation.domain.jobs import JOB_ID_PATTERN, Job, JobState

router = APIRouter()


class JobIdConvertor(Convertor[str]):
    """道の中の仕事の ID だけに合う形（GET /jobs/{id} が /jobs/{id}:cancel を拾わないように）。"""

    regex = JOB_ID_PATTERN.strip("^$")

    def convert(self, value: str) -> str:
        return value

    def to_string(self, value: str) -> str:
        return value


register_url_convertor("job_id", JobIdConvertor())

JobId = Annotated[str, Path(pattern=JOB_ID_PATTERN, description="仕事の ID")]


def find_job(ctx: ApiContext, job_id: str) -> tuple[Book, Job]:
    for book in ctx.catalog.books():
        job = ctx.services(book).jobs.get(job_id)
        if job is not None:
            return book, job
    raise ApiProblem(404, "job_missing", f"仕事がありません：{job_id}")


@router.get("/jobs/{job_id:job_id}")
def get_job(ctx: Context, job_id: JobId) -> JobInfo:
    book, job = find_job(ctx, job_id)
    return JobInfo.of_job(job, book.id)


@router.get("/jobs")
def list_jobs(
    ctx: Context,
    book_id: Annotated[str | None, Query(description="この本の仕事だけ")] = None,
    state: Annotated[JobState | None, Query(description="この状態の仕事だけ")] = None,
    cursor: Cursor = None,
    limit: Limit = DEFAULT_LIMIT,
) -> JobPage:
    """仕事（新しく受け付けた順）。"""
    books = [ctx.book_or_404(book_id)] if book_id else ctx.catalog.books()
    found = sorted(
        (
            JobInfo.of_job(job, book.id)
            for book in books
            for job in ctx.services(book).jobs.jobs()
            if state is None or job.state == state
        ),
        key=lambda job: job.id,
        reverse=True,
    )
    page, next_cursor = paginate(
        found, key=lambda job: job.id, cursor=cursor, limit=limit, descending=True
    )
    return JobPage(items=page, next_cursor=next_cursor)


# 動いている仕事の取り消しをワーカーに頼んだあと、止まったのを待つ長さ（過ぎれば動いたまま返す）
CANCEL_WAIT_SECONDS = 3.0


@router.post("/jobs/{job_id:job_id}:cancel")
async def cancel_job(ctx: Context, job_id: JobId) -> JobInfo:
    """仕事を取り消す。待っていればすぐ取り消し、動いていればワーカーに頼んで、止まるのを少し待つ
    （止まりきらなければ running のまま返し、終わりは仕事を読んで見る。#270）。終わった仕事は 409。
    """
    book, _ = find_job(ctx, job_id)
    services = ctx.services(book)
    try:
        job = ctx.board.cancel(services, job_id)
    except JobFinishedError as error:
        raise ApiProblem(409, "job_finished", str(error)) from error
    deadline = time.monotonic() + CANCEL_WAIT_SECONDS
    while job.active and time.monotonic() < deadline:
        await asyncio.sleep(0.05)
        job = services.jobs.get(job_id) or job
    return JobInfo.of_job(job, book.id)
