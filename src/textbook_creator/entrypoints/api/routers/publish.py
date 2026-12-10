"""公開（#74）：公開の設定、本の公開用の名前、テスト公開と公開。

公開は git の clone・push を待つので、数十秒から数分かかる（同期の関数にして、FastAPI の
スレッドで動かす）。
"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException

from textbook_creator.application import publishing
from textbook_creator.application.supervisor import BookBusyError, BookMissingError
from textbook_creator.domain.publishing import (
    PublishError,
    PublishFailedError,
    PublishSettings,
    PublishTarget,
)
from textbook_creator.entrypoints.api.deps import Context, protected

router = APIRouter()


@router.get("/publish/settings")
def publish_settings(ctx: Context) -> dict[str, Any]:
    """公開用リポジトリの URL と、Cloudflare Pages のサイトの URL（3 冊で共通）。"""
    return ctx.publisher.settings().to_json()


@router.post("/publish/settings", dependencies=protected)
def save_publish_settings(
    ctx: Context,
    repo_url: Annotated[str, Body()],
    site_url: Annotated[str, Body()] = "",
) -> dict[str, Any]:
    settings = PublishSettings(repo_url=repo_url.strip(), site_url=site_url.strip())
    ctx.publisher.save_settings(settings)
    return settings.to_json()


@router.post("/books/{book_id}/publish", dependencies=protected)
def publish_book(
    ctx: Context, book_id: str, target: Annotated[PublishTarget, Body(embed=True)]
) -> dict[str, Any]:
    """テスト公開（preview ブランチ）か公開（main ブランチ）。押したときだけ出す。"""
    book = ctx.book_or_404(book_id)
    try:
        result = publishing.publish_book(ctx.supervisor, ctx.publisher, book, target)
    except PublishError as error:
        raise HTTPException(400, str(error)) from error
    except BookBusyError as error:
        raise HTTPException(409, str(error)) from error
    except BookMissingError as error:
        raise HTTPException(404, str(error)) from error
    except PublishFailedError as error:
        raise HTTPException(502, f"公開に失敗しました：{error}") from error
    return result.to_json()
