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

かかった時間は、失敗しても段ごとに 1 行でログに出す（#312）。流れの 1 回は OpenTelemetry の
CI/CD の規約のパイプラインのスパン、段はタスクのスパンにもなり、出した回数・出るまでの時間・
戻すまでの時間を指標に残す（#320。delivery/application/telemetry.py）。
"""

import logging
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from textbook_creator.application.publishing import (
    build_release_from_version,
    check_ready_to_publish,
    push_backup,
    version_recorded_at,
)
from textbook_creator.application.supervisor import Supervisor
from textbook_creator.application.versioning import publish_message
from textbook_creator.common.timing import StepTimer
from textbook_creator.delivery.application.deployments import (
    Delivery,
    check_promote,
    check_roll_back,
    promote,
    roll_back,
    store_and_deploy,
)
from textbook_creator.delivery.application.publishing import check_ready_to_deploy
from textbook_creator.delivery.application.telemetry import pipeline_run, record_lead_time
from textbook_creator.delivery.domain.deployments import DeploymentAction
from textbook_creator.delivery.domain.publishing import (
    BRANCHES,
    TARGET_LABELS,
    PublishResult,
    PublishTarget,
)
from textbook_creator.domain.book import Book
from textbook_creator.entrypoints.telemetry import tool_version

logger = logging.getLogger(__name__)


def check_publish(delivery: Delivery, book: Book, target: PublishTarget) -> None:
    """出す前に分かる問題を確かめる（仕事を受け付ける前に。何も変えない。#269）。

    だめなら PublishError か NotReadyToPublishError。
    """
    check_ready_to_deploy(delivery.publisher)
    check_ready_to_publish(book)
    if target is PublishTarget.PRODUCTION:
        check_promote(delivery, book.publish_slug)


def check_roll_back_book(
    delivery: Delivery, book: Book, target: PublishTarget, release_id: str
) -> None:
    """戻す前に分かる問題を確かめる（何も変えない。#269）。だめなら PublishError の 1 つ。"""
    check_ready_to_publish(book)
    check_roll_back(delivery, book.publish_slug, target, release_id)


DONE_LABELS: dict[DeploymentAction, str] = {
    DeploymentAction.DEPLOY: "{target}しました",
    DeploymentAction.PROMOTE: "{target}しました",
    DeploymentAction.ROLLBACK: "{target}を戻しました",
}


def result_summary(result: PublishResult) -> str:
    """出した結果の一言（仕事の summary。画面に出す。#269）。"""
    if not result.changed:
        return "前に出したものと中身が同じなので、何もしませんでした"
    action = DeploymentAction(result.action)
    done = DONE_LABELS[action].format(target=TARGET_LABELS[result.target])
    where = f"（{result.branch} ブランチ・commit {(result.commit or '')[:7]}）"
    wait = "Cloudflare Pages が出し終わるまで、1〜2 分かかります"
    # 画面が URL をリンクにするので、URL は最後に置く
    url = f"。本の URL：{result.url}" if result.url else ""
    return f"{done}{where}。{wait}{url}"


def publish_book(
    supervisor: Supervisor, delivery: Delivery, book: Book, target: PublishTarget
) -> PublishResult:
    """テスト公開なら本のバージョンからリリースを作って出し、公開ならテスト公開のものを上げる。

    前に分かる問題は PublishError か NotReadyToPublishError（どれも何も変えていない）。
    git が失敗したら PublishFailedError。
    """
    action = (
        DeploymentAction.PROMOTE if target is PublishTarget.PRODUCTION else DeploymentAction.DEPLOY
    )
    with pipeline_run(action, target, book.id, book.publish_slug):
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
    measure_lead_time(supervisor, delivery, book, result)
    return result


def measure_lead_time(
    supervisor: Supervisor, delivery: Delivery, book: Book, result: PublishResult
) -> None:
    """公開に出したとき、本のバージョンを記録してから出るまでの時間を指標に残す（#320）。"""
    if result.target is not PublishTarget.PRODUCTION:
        return
    history = delivery.deployments.history()
    if not history:
        return
    recorded_at = version_recorded_at(supervisor, book, result.book_version)
    if recorded_at is not None:
        record_lead_time(history[-1], recorded_at)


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
    with pipeline_run(DeploymentAction.ROLLBACK, target, book.id, book.publish_slug):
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
