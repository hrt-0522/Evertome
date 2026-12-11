"""配布の流れを観測に出す（#320。docs/design/delivery.md の「観測へのつなぎ」）。

- 流れの 1 回（テスト公開・公開・戻す）：OpenTelemetry の CI/CD の規約の「パイプラインの 1 回」の
  スパン。段（common/timing.py の StepTimer）はその子の「タスク」のスパン
- 出した 1 回：deployment.*（公開の先・配布の記録の ID・結果）を、パイプラインのスパンに付ける
- 4 つの指標（DORA を本に読み替えたもの）：出した回数・出るまでの時間・戻した割合
  （出した回数を action で分けて数える）・戻すまでの時間

使うのは OpenTelemetry の API だけ（SDK と送り先は entrypoints/telemetry.py）。
CI/CD の規約は「リリース候補」、deployment.id・deployment.status は「開発中」で、名前が
変わりうる。だから名前はここだけに書き、一覧にバージョンを付ける。
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Any

from opentelemetry import metrics, trace
from opentelemetry.trace import Status, StatusCode

from textbook_creator.delivery.domain.deployments import (
    Deployment,
    DeploymentAction,
    DeploymentStatus,
)
from textbook_creator.delivery.domain.publishing import PublishTarget

NAMES_VERSION = "1.0.0"
SCHEMA_URL = f"https://github.com/hrt-0522/textbook-creator/schemas/delivery/{NAMES_VERSION}"
INSTRUMENTATION_NAME = "textbook_creator.delivery"

# OpenTelemetry の規約の名前
PIPELINE_NAME = "cicd.pipeline.name"
PIPELINE_ACTION = "cicd.pipeline.action.name"
PIPELINE_RUN_ID = "cicd.pipeline.run.id"
PIPELINE_RESULT = "cicd.pipeline.result"
ENVIRONMENT = "deployment.environment.name"
DEPLOYMENT_ID = "deployment.id"
DEPLOYMENT_STATUS = "deployment.status"
ERROR_TYPE = "error.type"
# 本の言葉（約束 1 のバージョンの印と、配布の言葉）
BOOK_ID = "textbook.book.id"
BOOK_VERSION = "textbook.book.git_version"
RELEASE_ID = "textbook.release.id"
ACTION = "textbook.deployment.action"
PUBLISH_SLUG = "textbook.book.publish_slug"

PIPELINE = "publish-book"
ACTION_RUN = "RUN"
RESULT_SUCCESS = "success"
RESULT_FAILURE = "failure"

# 公開の先を規約の値に読み替える（テスト公開は確かめる場所なので staging）
ENVIRONMENT_NAMES: dict[PublishTarget, str] = {
    PublishTarget.PREVIEW: "staging",
    PublishTarget.PRODUCTION: "production",
}

DEPLOYMENTS = "textbook.delivery.deployments"
LEAD_TIME = "textbook.delivery.lead_time"
TIME_TO_RESTORE = "textbook.delivery.time_to_restore"


def tracer() -> trace.Tracer:
    return trace.get_tracer(INSTRUMENTATION_NAME, schema_url=SCHEMA_URL)


def meter() -> metrics.Meter:
    return metrics.get_meter(INSTRUMENTATION_NAME, schema_url=SCHEMA_URL)


@contextmanager
def pipeline_run(
    action: DeploymentAction, target: PublishTarget, book_id: str, slug: str
) -> Iterator[trace.Span]:
    """流れの 1 回のスパン（名前は「RUN publish-book」）。中の段はその子になる。"""
    attributes: dict[str, Any] = {
        PIPELINE_NAME: PIPELINE,
        PIPELINE_ACTION: ACTION_RUN,
        ACTION: action.value,
        ENVIRONMENT: ENVIRONMENT_NAMES[target],
        BOOK_ID: book_id,
        PUBLISH_SLUG: slug,
    }
    with tracer().start_as_current_span(
        f"{ACTION_RUN} {PIPELINE}",
        attributes=attributes,
        record_exception=True,
        set_status_on_exception=True,
    ) as span:
        try:
            yield span
        except BaseException as error:
            span.set_attribute(PIPELINE_RESULT, RESULT_FAILURE)
            span.set_attribute(ERROR_TYPE, type(error).__name__)
            raise
        span.set_attribute(PIPELINE_RESULT, RESULT_SUCCESS)
        span.set_status(Status(StatusCode.OK))


def seconds_between(start: str, end: str) -> float:
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()


def record_deployment(deployment: Deployment) -> None:
    """出した 1 回を、今のスパン（パイプラインの 1 回）の属性と、出した回数に残す。"""
    span = trace.get_current_span()
    span.set_attributes(
        {
            DEPLOYMENT_ID: deployment.id,
            DEPLOYMENT_STATUS: deployment.status.value,
            PIPELINE_RUN_ID: deployment.id,
            RELEASE_ID: deployment.release_id,
            BOOK_VERSION: deployment.book_version,
        }
    )
    meter().create_counter(
        DEPLOYMENTS, unit="{deployment}", description="出した回数（公開の先・やり方・結果ごと）"
    ).add(
        1,
        {
            ENVIRONMENT: ENVIRONMENT_NAMES[deployment.environment],
            ACTION: deployment.action.value,
            DEPLOYMENT_STATUS: deployment.status.value,
            BOOK_ID: deployment.book_id,
        },
    )


def record_lead_time(deployment: Deployment, recorded_at: str) -> None:
    """出るまでの時間：本のバージョンを記録してから、公開（本番）に出るまで。"""
    if (
        deployment.environment is not PublishTarget.PRODUCTION
        or deployment.status is not DeploymentStatus.SUCCEEDED
    ):
        return
    meter().create_histogram(
        LEAD_TIME, unit="s", description="本のバージョンを記録してから、公開に出るまで"
    ).record(
        max(0.0, seconds_between(recorded_at, deployment.finished_at)),
        {BOOK_ID: deployment.book_id, ACTION: deployment.action.value},
    )


def record_time_to_restore(replaced: Deployment, rollback: Deployment) -> None:
    """戻すまでの時間：戻される前のものを出してから、戻し終えるまで。"""
    if rollback.status is not DeploymentStatus.SUCCEEDED:
        return
    meter().create_histogram(
        TIME_TO_RESTORE, unit="s", description="出したものを、前のものに戻し終えるまで"
    ).record(
        max(0.0, seconds_between(replaced.finished_at, rollback.finished_at)),
        {ENVIRONMENT: ENVIRONMENT_NAMES[rollback.environment], BOOK_ID: rollback.book_id},
    )
