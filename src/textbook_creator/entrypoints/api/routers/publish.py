"""公開（#74）：公開の設定と、テスト公開・公開・戻す、配布の記録。

型は schemas/publishing.py（#148）。

本ごとの公開用の名前は、本の設定（PATCH /books/{id}/settings の publish_slug）で決める。
公開は git の clone・push を待つので、数十秒から数分かかる（同期の関数にして、FastAPI の
スレッドで動かす。仕事（202）にするのは #149）。
"""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import APIRouter, Response

from textbook_creator.application.publishing import NotReadyToPublishError
from textbook_creator.application.supervisor import BookMissingError
from textbook_creator.delivery.application import publishing
from textbook_creator.delivery.application.deployments import deployments_view
from textbook_creator.delivery.domain.publishing import (
    PublishError,
    PublishFailedError,
    PublishTarget,
)
from textbook_creator.delivery.domain.publishing import PublishSettings as DomainPublishSettings
from textbook_creator.entrypoints import publishing as publish_flow
from textbook_creator.entrypoints.api.deps import Context
from textbook_creator.entrypoints.api.headers import IfMatch
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.publishing import (
    Deployments,
    EnvironmentState,
    PublishRequest,
    PublishResult,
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
    """公開の失敗を、API の問題の答えにする。"""
    try:
        yield
    except (PublishError, NotReadyToPublishError) as error:
        raise ApiProblem(400, "publish_not_ready", str(error)) from error
    except BookMissingError as error:
        raise ApiProblem(404, "book_missing", str(error)) from error
    except PublishFailedError as error:
        raise ApiProblem(502, "publish_failed", f"公開に失敗しました：{error}") from error


@router.post("/books/{book_id}:publish")
def publish_book(ctx: Context, book_id: str, request: PublishRequest) -> PublishResult:
    """テスト公開（preview ブランチ）か公開（main ブランチ）。押したときだけ出す。

    テスト公開は、本のバージョンからリリースを作って出す。ループが動いていても止めず、ループが
    最後に記録したバージョンから作る（#318）。公開は、テスト公開に今出ているリリースを作り直さずに
    上げる（#319）。設定・公開用の名前・書き出した本・テスト公開に出ているものがなければ 400、
    git が失敗したら 502。
    """
    book = ctx.book_or_404(book_id)
    with publish_problems():
        result = publish_flow.publish_book(ctx.supervisor, ctx.delivery, book, request.target)
    return PublishResult.of(result.to_json())


@router.post("/books/{book_id}:rollback")
def roll_back_book(ctx: Context, book_id: str, request: RollbackRequest) -> PublishResult:
    """前にその公開の先に出したリリースを、作り直さずにもう一度出す（#319）。

    そのリリースを前に出したことがないか、置き場に残っていなければ 400、git が失敗したら 502。
    """
    book = ctx.book_or_404(book_id)
    with publish_problems():
        result = publish_flow.roll_back_book(ctx.delivery, book, request.target, request.release_id)
    return PublishResult.of(result.to_json())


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
