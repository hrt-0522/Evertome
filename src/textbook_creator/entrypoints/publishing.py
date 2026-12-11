"""テスト公開・公開の流れを組む（#74）。生成と配布の両方を知ってよいのは entrypoints だけ。

1. 配布：公開用リポジトリの設定があるかを確かめる（なければ、本に触る前に断る）
2. 生成：本のサイトを組み直して一時の場所へ写す（application/publishing.py）
3. 配布：写しを公開の先のブランチに置く（delivery/application/publishing.py）
4. 生成：本の控えに送る

かかった時間は、失敗しても段ごとに 1 行でログに出す（#312）。
"""

import logging
import tempfile
from pathlib import Path

from textbook_creator.application.publishing import (
    check_ready_to_publish,
    push_backup,
    snapshot_site,
)
from textbook_creator.application.supervisor import Supervisor
from textbook_creator.application.versioning import publish_message
from textbook_creator.common.timing import StepTimer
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


def publish_book(
    supervisor: Supervisor, publisher: SitePublisher, book: Book, target: PublishTarget
) -> PublishResult:
    """本のサイトを、公開の先のブランチに置く。

    前に分かる問題は PublishError か NotReadyToPublishError、ループが動いていれば BookBusyError
    （どれも何も変えていない）。git が失敗したら PublishFailedError。
    """
    check_ready_to_deploy(publisher)
    check_ready_to_publish(book)
    timer = StepTimer()
    try:
        with tempfile.TemporaryDirectory(prefix="textbook-publish-") as temporary:
            snapshot = Path(temporary) / "site"
            source = snapshot_site(
                supervisor,
                book,
                snapshot,
                version_message=publish_message(TARGET_LABELS[target], BRANCHES[target]),
                timer=timer,
            )
            result = deploy_site(
                publisher,
                snapshot,
                slug=source.slug,
                title=source.title,
                metadata=PublishMetadata(
                    description=source.description, audience=source.audience, goals=source.goals
                ),
                target=target,
                timer=timer,
            )
        push_backup(supervisor, book, timer)
    finally:
        logger.info("%s：%sにかかった時間：%s", book.id, TARGET_LABELS[target], timer.summary())
    return result
