"""テスト公開・公開・戻すの流れを組む（#74・#319）。

生成と配布の両方を知ってよいのは entrypoints だけ。

テスト公開：
1. 配布：公開用リポジトリの設定があるかを確かめる（なければ、本に触る前に断る）
2. 生成：本のバージョンから、公開できる本のバージョン（約束 5 のリリース）を作る
   （application/publishing.py。ループは止めない。#318）
3. 配布：リリースを成果物の置き場に置き、テスト公開（preview）に出して記録する
   （delivery/application/deployments.py）
4. 生成：本の控えに送る

公開：テスト公開に今出ているリリースを、作り直さずに公開（main）に上げる（配布だけ。#319）。
戻す：前にその公開の先に出したリリースを、もう一度出す（配布だけ）。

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
from textbook_creator.delivery.application.deployments import (
    Delivery,
    promote,
    roll_back,
    store_and_deploy,
)
from textbook_creator.delivery.application.publishing import check_ready_to_deploy
from textbook_creator.delivery.domain.publishing import (
    BRANCHES,
    TARGET_LABELS,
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
    supervisor: Supervisor, delivery: Delivery, book: Book, target: PublishTarget
) -> PublishResult:
    """テスト公開なら本のバージョンからリリースを作って出し、公開ならテスト公開のものを上げる。

    前に分かる問題は PublishError か NotReadyToPublishError（どれも何も変えていない）。
    git が失敗したら PublishFailedError。
    """
    check_ready_to_deploy(delivery.publisher)
    check_ready_to_publish(book)
    timer = StepTimer()
    try:
        if target is PublishTarget.PRODUCTION:
            result = promote(delivery, book.publish_slug, timer)
        else:
            result = build_and_deploy_preview(supervisor, delivery, book, timer)
    finally:
        logger.info("%s：%sにかかった時間：%s", book.id, TARGET_LABELS[target], timer.summary())
    log_result(book, result)
    return result


def build_and_deploy_preview(
    supervisor: Supervisor, delivery: Delivery, book: Book, timer: StepTimer
) -> PublishResult:
    target = PublishTarget.PREVIEW
    with tempfile.TemporaryDirectory(prefix="textbook-publish-") as temporary:
        package = Path(temporary) / "release.tar"
        build_release_from_version(
            supervisor,
            book,
            package,
            version_message=publish_message(TARGET_LABELS[target], BRANCHES[target]),
            service_version=tool_version(),
            built_at=datetime.now(UTC),
            timer=timer,
        )
        result = store_and_deploy(delivery, package, target, timer)
    push_backup(supervisor, book, timer)
    return result


def roll_back_book(
    delivery: Delivery, book: Book, target: PublishTarget, release_id: str
) -> PublishResult:
    """前にその公開の先に出したリリースを、もう一度出す（作り直さない）。

    戻せなければ CannotRollBackError（PublishError の 1 つ。何も変えていない）。
    """
    check_ready_to_deploy(delivery.publisher)
    check_ready_to_publish(book)
    timer = StepTimer()
    try:
        result = roll_back(delivery, book.publish_slug, target, release_id, timer)
    finally:
        logger.info(
            "%s：%sを戻すのにかかった時間：%s", book.id, TARGET_LABELS[target], timer.summary()
        )
    log_result(book, result)
    return result


def log_result(book: Book, result: PublishResult) -> None:
    logger.info(
        "%s：%sに %s したリリース %s（本のバージョン %s）",
        book.id,
        TARGET_LABELS[result.target],
        result.action,
        result.release_id[:12],
        result.book_version[:7],
    )
