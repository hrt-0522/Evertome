"""配布の記録の規則（delivery/domain/deployments.py。#319）。"""

import pytest

from textbook_creator.delivery.domain.deployments import (
    CannotRollBackError,
    Deployment,
    DeploymentAction,
    DeploymentStatus,
    check_rollback,
    current_deployment,
    releases_to_keep,
)
from textbook_creator.delivery.domain.publishing import PublishTarget

PREVIEW = PublishTarget.PREVIEW
PRODUCTION = PublishTarget.PRODUCTION


def deployment(
    release_id: str,
    environment: PublishTarget = PREVIEW,
    slug: str = "devops",
    status: DeploymentStatus = DeploymentStatus.SUCCEEDED,
    action: DeploymentAction = DeploymentAction.DEPLOY,
) -> Deployment:
    return Deployment(
        id=f"{release_id}-{environment}",
        environment=environment,
        slug=slug,
        book_id=slug,
        release_id=release_id,
        book_version="abc1234",
        action=action,
        started_at="2026-12-11T10:00:00+00:00",
        finished_at="2026-12-11T10:01:00+00:00",
        status=status,
    )


def test_a_deployment_survives_the_round_trip_through_json():
    item = deployment("r1", PRODUCTION, action=DeploymentAction.PROMOTE)
    assert Deployment.from_json(item.to_json()) == item


def test_the_current_deployment_is_the_last_success_for_that_target_and_book():
    history = [
        deployment("r1"),
        deployment("r2"),
        deployment("r3", status=DeploymentStatus.FAILED),
        deployment("r9", slug="other"),
        deployment("r1", PRODUCTION),
    ]
    assert current_deployment(history, PREVIEW, "devops").release_id == "r2"
    assert current_deployment(history, PRODUCTION, "devops").release_id == "r1"
    assert current_deployment(history, PRODUCTION, "other") is None


def test_roll_back_only_to_a_release_that_target_had_before():
    history = [deployment("r1"), deployment("r2", status=DeploymentStatus.FAILED)]
    assert check_rollback(history, PREVIEW, "devops", "r1").release_id == "r1"
    with pytest.raises(CannotRollBackError):
        check_rollback(history, PREVIEW, "devops", "r2")  # 失敗した 1 回は戻す先にならない
    with pytest.raises(CannotRollBackError):
        check_rollback(history, PRODUCTION, "devops", "r1")
    with pytest.raises(CannotRollBackError):
        check_rollback(history, PREVIEW, "other", "r1")


def test_keep_the_newest_releases_of_each_book_and_whatever_is_live():
    history = [deployment("old", PRODUCTION)] + [deployment(f"r{index}") for index in range(4)]
    history.append(deployment("x1", slug="other"))
    kept = releases_to_keep(history, keep=2)
    # 公開に出ている old は古くても残す。テスト公開は新しい 2 つ。ほかの本は別に数える
    assert kept == {"old", "r3", "r2", "x1"}


def test_failed_deployments_do_not_count_as_kept():
    history = [deployment("r1"), deployment("r2", status=DeploymentStatus.FAILED)]
    assert releases_to_keep(history, keep=5) == {"r1"}
