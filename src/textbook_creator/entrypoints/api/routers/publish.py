"""公開（#74）：公開の設定と、テスト公開・公開。型は schemas/publishing.py（#148）。

本ごとの公開用の名前は、本の設定（PATCH /books/{id}/settings の publish_slug）で決める。
公開は git の clone・push を待つので、数十秒から数分かかる（同期の関数にして、FastAPI の
スレッドで動かす。仕事（202）にするのは #149）。
"""

from fastapi import APIRouter, Response

from textbook_creator.application.publishing import NotReadyToPublishError
from textbook_creator.application.supervisor import BookBusyError, BookMissingError
from textbook_creator.delivery.application import publishing
from textbook_creator.delivery.domain.publishing import PublishError, PublishFailedError
from textbook_creator.delivery.domain.publishing import PublishSettings as DomainPublishSettings
from textbook_creator.entrypoints import publishing as publish_flow
from textbook_creator.entrypoints.api.deps import Context
from textbook_creator.entrypoints.api.headers import IfMatch
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.publishing import (
    PublishRequest,
    PublishResult,
    PublishSettings,
    PublishSettingsUpdate,
)

router = APIRouter()


def settings_response(data: dict, response: Response) -> PublishSettings:
    settings = PublishSettings.of(data)
    response.headers["ETag"] = settings.etag
    return settings


@router.get("/publish-settings")
def get_publish_settings(ctx: Context, response: Response) -> PublishSettings:
    """公開用リポジトリの URL と、Cloudflare Pages のサイトの URL（全部の本で共通）。"""
    return settings_response(publishing.publish_settings_view(ctx.publisher), response)


@router.put("/publish-settings")
def save_publish_settings(
    ctx: Context, request: PublishSettingsUpdate, response: Response, if_match: IfMatch
) -> PublishSettings:
    """公開の設定を丸ごと置き換える。"""
    settings = DomainPublishSettings(repo_url=request.repo_url, site_url=request.site_url)
    data = publishing.save_publish_settings(ctx.publisher, settings, if_match)
    return settings_response(data, response)


@router.post("/books/{book_id}:publish")
def publish_book(ctx: Context, book_id: str, request: PublishRequest) -> PublishResult:
    """テスト公開（preview ブランチ）か公開（main ブランチ）。押したときだけ出す。

    設定・公開用の名前・書き出した本がなければ 400、ループが動いていれば 409、git が失敗したら 502。
    """
    book = ctx.book_or_404(book_id)
    try:
        result = publish_flow.publish_book(ctx.supervisor, ctx.publisher, book, request.target)
    except (PublishError, NotReadyToPublishError) as error:
        raise ApiProblem(400, "publish_not_ready", str(error)) from error
    except BookBusyError as error:
        raise ApiProblem(409, "book_busy", str(error)) from error
    except BookMissingError as error:
        raise ApiProblem(404, "book_missing", str(error)) from error
    except PublishFailedError as error:
        raise ApiProblem(502, "publish_failed", f"公開に失敗しました：{error}") from error
    return PublishResult.of(result.to_json())
