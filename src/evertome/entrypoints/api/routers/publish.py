"""公開（#74）：公開の設定と、テスト公開・公開・戻す、配布の記録。

型は schemas/publishing.py（#148）。

本ごとの公開用の名前は、本の設定（PATCH /books/{id}/settings の publish_slug）で決める。
公開・戻すは git の clone・push を待つので、数十秒から数分かかる。前に分かる問題（設定・公開用の
名前・テスト公開に出ていない・戻せない）は受け付ける前に確かめて 400 にし、残りは仕事（202）にして
裏で動かす（#269）。結果は GET /deployments と、仕事の summary（出した URL など）で読む。
"""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import APIRouter, Response

from evertome.delivery.application import publishing
from evertome.delivery.application.deployments import deployments_view
from evertome.delivery.domain.publishing import (
    PublishError,
    PublishTarget,
)
from evertome.delivery.domain.publishing import PublishSettings as DomainPublishSettings
from evertome.entrypoints import publishing as publish_flow
from evertome.entrypoints.api.deps import ApiContext, Context
from evertome.entrypoints.api.headers import IfMatch
from evertome.entrypoints.api.jobs import accepted
from evertome.entrypoints.api.problems import ApiProblem
from evertome.entrypoints.api.schemas.jobs import IdempotencyKey, JobInfo
from evertome.entrypoints.api.schemas.publishing import (
    Deployments,
    EnvironmentState,
    PublishRequest,
    PublishSettings,
    PublishSettingsUpdate,
    RollbackRequest,
)
from evertome.generation.application.publishing import NotReadyToPublishError
from evertome.generation.application.supervisor import BookMissingError
from evertome.generation.domain.jobs import JobKind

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


def accepted_delivery_job(
    ctx: ApiContext,
    book_id: str,
    kind: JobKind,
    params: dict[str, str],
    idempotency_key: str,
    response: Response,
) -> JobInfo:
    """公開・戻すの仕事を列に積む（動かすのはワーカー。entrypoints/worker.py。#270）。"""
    started = ctx.delivery_jobs.start(book_id, kind, params, idempotency_key or None)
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
    params = {"target": request.target.value}
    return accepted_delivery_job(ctx, book.id, "publish", params, idempotency_key, response)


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
    params = {"target": request.target.value, "release_id": request.release_id}
    return accepted_delivery_job(ctx, book.id, "rollback", params, idempotency_key, response)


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
