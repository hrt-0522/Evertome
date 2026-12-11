"""配布の記録の規則：どの公開の先に、どの本の、どのリリースを出したか（#319。docs/design/delivery.md）。

記録は「出した 1 回」を新しいものを後ろに足していくだけで、書き換えない。公開の先の今の中身
（望む状態）は、公開の先と本ごとに、最後に成功した 1 回から決まる。
- 出す（deploy）：生成が作ったリリースを、テスト公開に出す
- 上げる（promote）：テスト公開に出ているリリースを、作り直さずに公開に出す
- 戻す（rollback）：前にその公開の先に出したリリースを、もう一度出す
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from textbook_creator.delivery.domain.publishing import PublishError, PublishTarget

# 公開の先に出ているもののほかに、本ごとに残しておく（戻せる）リリースの数
KEEP_RELEASES = 5


class DeploymentAction(StrEnum):
    DEPLOY = "deploy"
    PROMOTE = "promote"
    ROLLBACK = "rollback"


class DeploymentStatus(StrEnum):
    SUCCEEDED = "succeeded"  # OpenTelemetry の deployment.status の値
    FAILED = "failed"


ACTION_LABELS: dict[DeploymentAction, str] = {
    DeploymentAction.DEPLOY: "出す",
    DeploymentAction.PROMOTE: "上げる",
    DeploymentAction.ROLLBACK: "戻す",
}

NOTHING_TO_PROMOTE = (
    "テスト公開に出ているものがありません。先に「テスト公開」で出して、確かめてから公開してください"
)
NOT_DEPLOYED_BEFORE = "このリリースは、この公開の先に出したことがないので戻せません"
RELEASE_GONE = "このリリースはもう残っていないので戻せません（古いものは消えます）"


class NothingToPromoteError(PublishError):
    """テスト公開に、この本のリリースが出ていない。"""


class CannotRollBackError(PublishError):
    """戻す先のリリースが、その公開の先に出したことがないか、もう残っていない。"""


@dataclass(frozen=True)
class Deployment:
    """出した 1 回。"""

    id: str
    environment: PublishTarget
    slug: str
    book_id: str
    release_id: str
    book_version: str
    action: DeploymentAction
    started_at: str  # ISO 8601
    finished_at: str
    status: DeploymentStatus
    changed: bool = False
    site_commit: str | None = None
    error: str = ""

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "environment": self.environment.value,
            "slug": self.slug,
            "book_id": self.book_id,
            "release_id": self.release_id,
            "book_version": self.book_version,
            "action": self.action.value,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "status": self.status.value,
            "changed": self.changed,
            "site_commit": self.site_commit,
            "error": self.error,
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Deployment":
        return cls(
            id=data["id"],
            environment=PublishTarget(data["environment"]),
            slug=data["slug"],
            book_id=data["book_id"],
            release_id=data["release_id"],
            book_version=data["book_version"],
            action=DeploymentAction(data["action"]),
            started_at=data["started_at"],
            finished_at=data["finished_at"],
            status=DeploymentStatus(data["status"]),
            changed=bool(data.get("changed", False)),
            site_commit=data.get("site_commit"),
            error=data.get("error", ""),
        )


def current_deployment(
    history: list[Deployment], environment: PublishTarget, slug: str
) -> Deployment | None:
    """公開の先に今出ているもの（その本で最後に成功した 1 回）。history は古い順。"""
    for deployment in reversed(history):
        if (
            deployment.environment is environment
            and deployment.slug == slug
            and deployment.status is DeploymentStatus.SUCCEEDED
        ):
            return deployment
    return None


def check_rollback(
    history: list[Deployment], environment: PublishTarget, slug: str, release_id: str
) -> Deployment:
    """戻してよいか確かめ、そのリリースを前に出した 1 回を返す。だめなら CannotRollBackError。"""
    for deployment in reversed(history):
        if (
            deployment.environment is environment
            and deployment.slug == slug
            and deployment.release_id == release_id
            and deployment.status is DeploymentStatus.SUCCEEDED
        ):
            return deployment
    raise CannotRollBackError(NOT_DEPLOYED_BEFORE)


def releases_to_keep(history: list[Deployment], keep: int = KEEP_RELEASES) -> set[str]:
    """残すリリース：どこかの公開の先に今出ているものと、本ごとに新しく出した keep 個。"""
    kept: set[str] = set()
    newest: dict[str, list[str]] = {}
    for deployment in reversed(history):
        if deployment.status is not DeploymentStatus.SUCCEEDED:
            continue
        current = current_deployment(history, deployment.environment, deployment.slug)
        if current is not None:
            kept.add(current.release_id)
        recent = newest.setdefault(deployment.slug, [])
        if deployment.release_id not in recent and len(recent) < keep:
            recent.append(deployment.release_id)
    for recent in newest.values():
        kept.update(recent)
    return kept
