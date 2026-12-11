"""配布の手順：公開の設定と、本のサイトを公開の先へ出すこと（#74。docs/design/delivery.md）。

本のサイトの写しを作るのは生成。ここは、受け取った写しを公開用リポジトリの、公開の先の
ブランチに置いてもらう（SitePublisher）だけで、本のフォルダも本の git も知らない。
"""

from pathlib import Path
from typing import Any

from textbook_creator.common.etags import StaleError, etag_of_json
from textbook_creator.common.timing import StepTimer
from textbook_creator.delivery.domain.ports import SitePublisher
from textbook_creator.delivery.domain.publishing import (
    BRANCHES,
    PublishError,
    PublishMetadata,
    PublishResult,
    PublishSettings,
    PublishTarget,
    book_url,
)

NO_REPOSITORY = (
    "公開用リポジトリの URL が設定されていません。成果物のページの「公開の設定」で入れてください"
)


class StalePublishSettingsError(StaleError):
    """渡された印が今の公開の設定と合わない（読んだあとに、ほかで変えられた）。"""


def publish_settings_etag(settings: PublishSettings) -> str:
    """公開の設定の印（HTTP の ETag の形）。"""
    return etag_of_json(settings.to_json())


def publish_settings_view(publisher: SitePublisher) -> dict[str, Any]:
    """公開の設定（全部の本で共通）と、その印。"""
    settings = publisher.settings()
    return {**settings.to_json(), "etag": publish_settings_etag(settings)}


def save_publish_settings(
    publisher: SitePublisher, settings: PublishSettings, expected_etag: str
) -> dict[str, Any]:
    """公開の設定を置き換える。印が合わなければ StalePublishSettingsError（何も変えない）。"""
    if expected_etag != publish_settings_etag(publisher.settings()):
        raise StalePublishSettingsError(
            "公開の設定は、読んだあとにほかで変えられました。読み直してから変えてください"
        )
    publisher.save_settings(
        PublishSettings(repo_url=settings.repo_url.strip(), site_url=settings.site_url.strip())
    )
    return publish_settings_view(publisher)


def check_ready_to_deploy(publisher: SitePublisher) -> None:
    """出す前に分かる配布の側の問題を確かめる。設定がなければ PublishError（何も変えない）。"""
    if not publisher.settings().repo_url:
        raise PublishError(NO_REPOSITORY)


def deploy_site(
    publisher: SitePublisher,
    site: Path,
    *,
    slug: str,
    title: str,
    metadata: PublishMetadata,
    target: PublishTarget,
    timer: StepTimer | None = None,
) -> PublishResult:
    """本のサイトの写し site を、公開の先のブランチの <slug>/ に置く。

    設定がなければ PublishError、git が失敗したら PublishFailedError。
    """
    check_ready_to_deploy(publisher)
    branch = BRANCHES[target]
    commit = publisher.publish(site, slug, title, branch, metadata=metadata, timer=timer)
    return PublishResult(
        target=target,
        branch=branch,
        changed=commit.changed,
        commit=commit.commit,
        url=book_url(publisher.settings().site_url, target, slug),
    )
