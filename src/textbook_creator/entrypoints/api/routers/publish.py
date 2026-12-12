"""公開（#74）：公開の設定と、テスト公開・公開・戻す、配布の記録。

型は schemas/publishing.py（#148）。

本ごとの公開用の名前は、本の設定（PATCH /books/{id}/settings の publish_slug）で決める。
公開・戻すは git の clone・push を待つので、数十秒から数分かかる。前に分かる問題（設定・公開用の
名前・テスト公開に出ていない・戻せない）は受け付ける前に確かめて 400 にし、残りは仕事（202）にして
裏で動かす（#269）。結果は GET /deployments と、仕事の summary（出した URL など）で読む。
"""

import asyncio
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from fastapi import APIRouter, Response

from textbook_creator.application.publishing import NotReadyToPublishError
from textbook_creator.application.supervisor import BookMissingError
from textbook_creator.delivery.application import publishing
from textbook_creator.delivery.application.deployments import deployments_view
from textbook_creator.delivery.domain.publishing import (
    PublishError,
    PublishFailedError,
    PublishResult,
    PublishTarget,
)
from textbook_creator.delivery.domain.publishing import PublishSettings as DomainPublishSettings
from textbook_creator.domain.jobs import JobKind
from textbook_creator.entrypoints import publishing as publish_flow
from textbook_creator.entrypoints.api.deps import ApiContext, Context
from textbook_creator.entrypoints.api.headers import IfMatch
from textbook_creator.entrypoints.api.jobs import accepted
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.jobs import IdempotencyKey, JobInfo
from textbook_creator.entrypoints.api.schemas.publishing import (
    Deployments,
    EnvironmentState,
    PublishRequest,
    PublishSettings,
    PublishSettingsUpdate,
    RollbackRequest,
)

router = APIRouter()


def settings_response(data: dict, response: Response) -> PublishSettings:
    settings = PublishSettings.of(data)
    response.headers["ETag"] = settings.etag
    return settings


@router.get("/publish-settings")
def get_publish_settings(ctx: Context, response: Response) -> PublishSettings:
    """公開用リポジトリの URL と、Cloudflare Pages のサイトの URL（全部の本で共通）。"""
    return settings_response(publishing.publish_settings_view(ctx.delivery.publisher), response)


@router.put("/publish-settings")
def save_publish_settings(
    ctx: Context, request: PublishSettingsUpdate, response: Response, if_match: IfMatch
) -> PublishSettings:
    """公開の設定を丸ごと置き換える。"""
    settings = DomainPublishSettings(repo_url=request.repo_url, site_url=request.site_url)
    data = publishing.save_publish_settings(ctx.delivery.publisher, settings, if_match)
    return settings_response(data, response)


@contextmanager
def publish_problems() -> Iterator[None]:
    """前に分かる公開の問題を、API の問題の答えにする。"""
    try:
        yield
    except (PublishError, NotReadyToPublishError) as error:
        raise ApiProblem(400, "publish_not_ready", str(error)) from error
    except BookMissingError as error:
        raise ApiProblem(404, "book_missing", str(error)) from error


class PublishJobError(RuntimeError):
    """仕事の中で公開に失敗した（仕事の error に、人に見せる文として残る）。"""


async def run_publish(work: Callable[[], PublishResult]) -> str:
    """公開の流れを裏のスレッドで動かし、結果の一言を返す。失敗は人に見せる文にする。"""
    try:
        result = await asyncio.to_thread(work)
    except PublishFailedError as error:
        raise PublishJobError(f"公開に失敗しました：{error}") from error
    except (PublishError, NotReadyToPublishError) as error:  # 受け付けたあとに変わったとき
        raise PublishJobError(str(error)) from error
    return publish_flow.result_summary(result)


async def start_delivery_job(
    ctx: ApiContext,
    book_id: str,
    kind: JobKind,
    work: Callable[[], PublishResult],
    idempotency_key: str,
    response: Response,
) -> JobInfo:
    async def job() -> str:
        return await run_publish(work)

    started = await ctx.delivery_jobs.start(book_id, job, kind, idempotency_key or None)
    return accepted(started, book_id, response)


@router.post("/books/{book_id}:publish", status_code=202)
async def publish_book(
    ctx: Context,
    book_id: str,
    request: PublishRequest,
    response: Response,
    idempotency_key: IdempotencyKey = "",
) -> JobInfo:
    """テスト公開（preview ブランチ）か公開（main ブランチ）を始める（202 と仕事）。

    押したときだけ出す。

    テスト公開は、本のバージョンからリリースを作って出す。ループが動いていても止めず、ループが
    最後に記録したバージョンから作る（#318）。公開は、テスト公開に今出ているリリースを作り直さずに
    上げる（#319）。設定・公開用の名前・書き出した本・テスト公開に出ているものがなければ、
    受け付けずに 400。公開・戻す・控えが動いていれば 409。git の失敗は仕事の error に出る。
    """
    book = ctx.book_or_404(book_id)
    with publish_problems():
        publish_flow.check_publish(ctx.delivery, book, request.target)

    def work() -> PublishResult:
        return publish_flow.publish_book(ctx.supervisor, ctx.delivery, book, request.target)

    return await start_delivery_job(ctx, book.id, "publish", work, idempotency_key, response)


@router.post("/books/{book_id}:rollback", status_code=202)
async def roll_back_book(
    ctx: Context,
    book_id: str,
    request: RollbackRequest,
    response: Response,
    idempotency_key: IdempotencyKey = "",
) -> JobInfo:
    """前にその公開の先に出したリリースを、作り直さずにもう一度出す（202 と仕事。#319・#269）。

    そのリリースを前に出したことがないか、置き場に残っていなければ、受け付けずに 400。
    """
    book = ctx.book_or_404(book_id)
    with publish_problems():
        publish_flow.check_roll_back_book(ctx.delivery, book, request.target, request.release_id)

    def work() -> PublishResult:
        return publish_flow.roll_back_book(ctx.delivery, book, request.target, request.release_id)

    return await start_delivery_job(ctx, book.id, "rollback", work, idempotency_key, response)


@router.get("/books/{book_id}/deployments")
def get_deployments(ctx: Context, book_id: str) -> Deployments:
    """本の公開の先ごとに今出ているものと、戻せるリリース、配布の記録（#319）。

    公開用の名前がまだなければ、どれも空。
    """
    book = ctx.book_or_404(book_id)
    if not book.publish_slug:
        return Deployments(
            environments=[
                EnvironmentState(target=target, current=None, rollback_candidates=[])
                for target in PublishTarget
            ],
            history=[],
        )
    return Deployments.of(deployments_view(ctx.delivery, book.publish_slug))
