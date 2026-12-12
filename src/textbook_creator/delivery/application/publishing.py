"""配布の手順：公開の設定と、本のサイトを公開の先へ出すこと（#74。docs/design/delivery.md）。

リリースを作るのは生成。ここは、置き場のリリースを公開の先に出してもらう（SitePublisher。
出すのは別のリポジトリの Reading Room。ADR 0066）だけで、本のフォルダも本の git も知らない。
"""

from pathlib import Path
from typing import Any

from textbook_creator.common.etags import StaleError, etag_of_json
from textbook_creator.common.timing import StepTimer
from textbook_creator.contracts.delivery import ReleaseManifest
from textbook_creator.delivery.domain.ports import SitePublisher
from textbook_creator.delivery.domain.publishing import (
    BRANCHES,
    PublishError,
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
    package: Path,
    manifest: ReleaseManifest,
    *,
    target: PublishTarget,
    timer: StepTimer | None = None,
) -> PublishResult:
    """置き場のリリース package を、公開の先に出してもらう（Reading Room。ADR 0066）。

    設定がなければ PublishError、出す途中で失敗したら PublishFailedError。
    """
    check_ready_to_deploy(publisher)
    commit = publisher.publish(package, manifest, target, timer=timer)
    return PublishResult(
        target=target,
        branch=BRANCHES[target],
        changed=commit.changed,
        commit=commit.commit,
        url=book_url(publisher.settings().site_url, target, manifest.book.slug),
    )
