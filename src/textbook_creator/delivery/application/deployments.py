"""配布の手順：リリースを置く・出す・上げる・戻す、配布の記録を読む（#319。docs/design/delivery.md）。

- 出す：生成が作ったリリースを成果物の置き場に置き、テスト公開に出す
- 上げる：テスト公開に今出ているリリースを、作り直さずに公開に出す
- 戻す：前にその公開の先に出したリリースを、もう一度出す
出した 1 回は、成功しても失敗しても配布の記録に残す。出したあと、要らなくなったリリースを消す。
"""

import tempfile
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from textbook_creator.common.timing import StepTimer
from textbook_creator.contracts.delivery import ReleaseManifest, extract_release
from textbook_creator.delivery.application.publishing import check_ready_to_deploy, deploy_site
from textbook_creator.delivery.application.telemetry import (
    record_deployment,
    record_time_to_restore,
)
from textbook_creator.delivery.domain.deployments import (
    NOTHING_TO_PROMOTE,
    RELEASE_GONE,
    CannotRollBackError,
    Deployment,
    DeploymentAction,
    DeploymentStatus,
    NothingToPromoteError,
    check_rollback,
    current_deployment,
    releases_to_keep,
)
from textbook_creator.delivery.domain.ports import DeploymentLedger, ReleaseStore, SitePublisher
from textbook_creator.delivery.domain.publishing import (
    PublishMetadata,
    PublishResult,
    PublishTarget,
    UnknownReleaseError,
)

HISTORY_LIMIT = 20


@dataclass(frozen=True)
class Delivery:
    """配布の基盤の部品：公開用リポジトリ・成果物の置き場・配布の記録。"""

    publisher: SitePublisher
    releases: ReleaseStore
    deployments: DeploymentLedger
    now: Callable[[], datetime] = lambda: datetime.now(UTC)


def store_and_deploy(
    delivery: Delivery, package: Path, target: PublishTarget, timer: StepTimer | None = None
) -> PublishResult:
    """生成が作ったリリースを置き場に置き、公開の先に出す。"""
    check_ready_to_deploy(delivery.publisher)
    timer = timer or StepTimer()
    with timer.step("リリースを置く"):
        manifest = delivery.releases.put(package)
    return deploy_release(delivery, manifest, target, DeploymentAction.DEPLOY, timer)


def check_promote(delivery: Delivery, slug: str) -> Deployment:
    """公開に上げられるか確かめ、テスト公開に今出ている 1 回を返す。何も変えない（#269）。"""
    check_ready_to_deploy(delivery.publisher)
    current = current_deployment(delivery.deployments.history(), PublishTarget.PREVIEW, slug)
    if current is None:
        raise NothingToPromoteError(NOTHING_TO_PROMOTE)
    return current


def promote(delivery: Delivery, slug: str, timer: StepTimer | None = None) -> PublishResult:
    """テスト公開に今出ているリリースを、作り直さずに公開に出す。"""
    current = check_promote(delivery, slug)
    manifest = delivery.releases.manifest(current.release_id)
    return deploy_release(
        delivery, manifest, PublishTarget.PRODUCTION, DeploymentAction.PROMOTE, timer
    )


def roll_back(
    delivery: Delivery,
    slug: str,
    target: PublishTarget,
    release_id: str,
    timer: StepTimer | None = None,
) -> PublishResult:
    """前にその公開の先に出したリリースを、もう一度出す。"""
    manifest = check_roll_back(delivery, slug, target, release_id)
    return deploy_release(delivery, manifest, target, DeploymentAction.ROLLBACK, timer)


def check_roll_back(
    delivery: Delivery, slug: str, target: PublishTarget, release_id: str
) -> ReleaseManifest:
    """戻せるか確かめ、戻すリリースを返す。何も変えない（#269）。だめなら CannotRollBackError。"""
    check_ready_to_deploy(delivery.publisher)
    check_rollback(delivery.deployments.history(), target, slug, release_id)
    try:
        return delivery.releases.manifest(release_id)
    except UnknownReleaseError as error:
        raise CannotRollBackError(RELEASE_GONE) from error


def deploy_release(
    delivery: Delivery,
    manifest: ReleaseManifest,
    target: PublishTarget,
    action: DeploymentAction,
    timer: StepTimer | None = None,
) -> PublishResult:
    """置き場のリリースを取り出して公開の先に置き、成功も失敗も配布の記録に残す。"""
    timer = timer or StepTimer()
    started_at = delivery.now().isoformat()

    replaced = current_deployment(delivery.deployments.history(), target, manifest.book.slug)

    def record(status: DeploymentStatus, result: PublishResult | None, error: str = "") -> None:
        deployment = Deployment(
            id=uuid.uuid4().hex,
            environment=target,
            slug=manifest.book.slug,
            book_id=manifest.book.id,
            release_id=manifest.release_id,
            book_version=manifest.book.git_version,
            action=action,
            started_at=started_at,
            finished_at=delivery.now().isoformat(),
            status=status,
            changed=bool(result and result.changed),
            site_commit=result.commit if result else None,
            error=error,
        )
        delivery.deployments.append(deployment)
        record_deployment(deployment)
        if action is DeploymentAction.ROLLBACK and replaced is not None:
            record_time_to_restore(replaced, deployment)

    try:
        with tempfile.TemporaryDirectory(prefix="textbook-deploy-") as temporary:
            site = Path(temporary) / "site"
            with timer.step("リリースを取り出す"):
                extract_release(delivery.releases.path(manifest.release_id), site)
            result = deploy_site(
                delivery.publisher,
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
    except Exception as error:
        record(DeploymentStatus.FAILED, None, str(error)[:2000])
        raise
    record(DeploymentStatus.SUCCEEDED, result)
    prune_releases(delivery)
    return PublishResult(
        target=result.target,
        branch=result.branch,
        changed=result.changed,
        commit=result.commit,
        url=result.url,
        release_id=manifest.release_id,
        book_version=manifest.book.git_version,
        action=action.value,
    )


def prune_releases(delivery: Delivery) -> None:
    """公開の先に出ているものと、本ごとに新しく出したいくつかのほかは、置き場から消す。"""
    keep = releases_to_keep(delivery.deployments.history())
    for release_id in delivery.releases.release_ids():
        if release_id not in keep:
            delivery.releases.remove(release_id)


def current_release(delivery: Delivery, slug: str, target: PublishTarget) -> Deployment | None:
    """公開の先に今出ている 1 回（どのリリースか・本のどのバージョンか）。出していなければ None。

    評価の基盤が「今出ている本」を採点するときに使う（#343）。
    """
    return current_deployment(delivery.deployments.history(), target, slug)


def deployments_view(delivery: Delivery, slug: str) -> dict[str, Any]:
    """本の公開の先ごとの今の中身と、新しい順の記録、戻せるリリース。"""
    history = [item for item in delivery.deployments.history() if item.slug == slug]
    stored = set(delivery.releases.release_ids())
    environments = []
    for target in PublishTarget:
        current = current_deployment(history, target, slug)
        seen: list[str] = []
        for item in reversed(history):
            if (
                item.environment is target
                and item.status is DeploymentStatus.SUCCEEDED
                and item.release_id in stored
                and item.release_id not in seen
                and (current is None or item.release_id != current.release_id)
            ):
                seen.append(item.release_id)
        environments.append(
            {
                "target": target.value,
                "current": current.to_json() if current else None,
                "rollback_candidates": [
                    latest_of(history, target, release_id).to_json() for release_id in seen
                ],
            }
        )
    return {
        "environments": environments,
        "history": [item.to_json() for item in reversed(history)][:HISTORY_LIMIT],
    }


def latest_of(history: list[Deployment], target: PublishTarget, release_id: str) -> Deployment:
    return next(
        item
        for item in reversed(history)
        if item.environment is target
        and item.release_id == release_id
        and item.status is DeploymentStatus.SUCCEEDED
    )
