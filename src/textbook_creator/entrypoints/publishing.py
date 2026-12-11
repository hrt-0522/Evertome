"""テスト公開・公開の流れを組む（#74）。生成と配布の両方を知ってよいのは entrypoints だけ。

1. 配布：公開用リポジトリの設定があるかを確かめる（なければ、本に触る前に断る）
2. 生成：本のバージョンから、公開できる本のバージョン（約束 5 のリリース）を作る
   （application/publishing.py。ループは止めない。#318）
3. 配布：リリースの指紋を確かめて取り出し、公開の先のブランチに置く
   （delivery/application/publishing.py）
4. 生成：本の控えに送る

かかった時間は、失敗しても段ごとに 1 行でログに出す（#312）。
"""

import logging
import tempfile
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from textbook_creator.application.publishing import (
    build_release_from_version,
    check_ready_to_publish,
    push_backup,
)
from textbook_creator.application.supervisor import Supervisor
from textbook_creator.application.versioning import publish_message
from textbook_creator.common.timing import StepTimer
from textbook_creator.contracts.delivery import extract_release
from textbook_creator.delivery.application.publishing import check_ready_to_deploy, deploy_site
from textbook_creator.delivery.domain.ports import SitePublisher
from textbook_creator.delivery.domain.publishing import (
    BRANCHES,
    TARGET_LABELS,
    PublishMetadata,
    PublishResult,
    PublishTarget,
)
from textbook_creator.domain.book import Book

logger = logging.getLogger(__name__)

PACKAGE_NAME = "textbook-creator"


def tool_version() -> str:
    """動いている道具のバージョン（約束 1 の service.version）。"""
    try:
        return version(PACKAGE_NAME)
    except PackageNotFoundError:
        return "unknown"


def publish_book(
    supervisor: Supervisor, publisher: SitePublisher, book: Book, target: PublishTarget
) -> PublishResult:
    """本のバージョンからリリースを作り、公開の先のブランチに置く。

    前に分かる問題は PublishError か NotReadyToPublishError（どれも何も変えていない）。
    git が失敗したら PublishFailedError。
    """
    check_ready_to_deploy(publisher)
    check_ready_to_publish(book)
    timer = StepTimer()
    try:
        with tempfile.TemporaryDirectory(prefix="textbook-publish-") as temporary:
            package = Path(temporary) / "release.tar"
            manifest = build_release_from_version(
                supervisor,
                book,
                package,
                version_message=publish_message(TARGET_LABELS[target], BRANCHES[target]),
                service_version=tool_version(),
                built_at=datetime.now(UTC),
                timer=timer,
            )
            site = Path(temporary) / "site"
            with timer.step("リリースを取り出す"):
                extract_release(package, site)
            result = deploy_site(
                publisher,
                site,
                slug=manifest.book.slug,
                title=manifest.book.title,
                metadata=PublishMetadata(
                    description=manifest.metadata.description,
                    audience=manifest.metadata.audience,
                    goals=manifest.metadata.goals,
                ),
                target=target,
                timer=timer,
            )
        push_backup(supervisor, book, timer)
    finally:
        logger.info("%s：%sにかかった時間：%s", book.id, TARGET_LABELS[target], timer.summary())
    logger.info(
        "%s：%sしたリリース %s（本のバージョン %s）",
        book.id,
        TARGET_LABELS[target],
        manifest.release_id[:12],
        manifest.book.git_version[:7],
    )
    return result
