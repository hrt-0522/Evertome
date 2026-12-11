"""配布の基盤が外とつながる口（docs/design/delivery.md）。実装は delivery/adapters。"""

from pathlib import Path
from typing import Protocol, runtime_checkable

from textbook_creator.common.timing import StepTimer
from textbook_creator.contracts.delivery import ReleaseManifest
from textbook_creator.delivery.domain.deployments import Deployment
from textbook_creator.delivery.domain.publishing import (
    PublishCommit,
    PublishMetadata,
    PublishSettings,
)


@runtime_checkable
class SitePublisher(Protocol):
    """本のサイトを公開用リポジトリに置く（#74）。設定は 3 冊で共通。"""

    def settings(self) -> PublishSettings: ...

    def save_settings(self, settings: PublishSettings) -> None: ...

    def publish(
        self,
        site: Path,
        slug: str,
        title: str,
        branch: str,
        *,
        metadata: PublishMetadata | None = None,
        timer: StepTimer | None = None,
    ) -> PublishCommit:
        """site の中身を、branch の <slug>/ に置き換えて push する。トップの目次も作り直す。

        前と同じ中身なら commit しない。timer があれば、段ごとの秒数をそこに足す（#312）。
        失敗したら PublishFailedError（何が失敗したかと、git の出力）。
        """
        ...


@runtime_checkable
class ReleaseStore(Protocol):
    """成果物の置き場：リリース（約束 5 のパッケージ）を書き換えずに置く（#319）。"""

    def put(self, package: Path) -> ReleaseManifest:
        """パッケージの指紋を確かめて置き、説明書きを返す。同じリリースがあれば置き直さない。

        約束に合わなければ ReleaseError。
        """
        ...

    def path(self, release_id: str) -> Path:
        """置いたパッケージの場所。なければ UnknownReleaseError。"""
        ...

    def manifest(self, release_id: str) -> ReleaseManifest:
        """置いたリリースの説明書き。なければ UnknownReleaseError。"""
        ...

    def release_ids(self) -> list[str]: ...

    def remove(self, release_id: str) -> None: ...


@runtime_checkable
class DeploymentLedger(Protocol):
    """配布の記録：出した 1 回を後ろに足していく（書き換えない。#319）。"""

    def append(self, deployment: Deployment) -> None: ...

    def history(self) -> list[Deployment]:
        """古い順の、全部の記録。"""
        ...
