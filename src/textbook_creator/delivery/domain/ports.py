"""配布の基盤が外とつながる口（docs/design/delivery.md）。実装は delivery/adapters。"""

from pathlib import Path
from typing import Protocol, runtime_checkable

from textbook_creator.common.timing import StepTimer
from textbook_creator.contracts.delivery import ReleaseManifest
from textbook_creator.delivery.domain.deployments import Deployment
from textbook_creator.delivery.domain.publishing import (
    PublishCommit,
    PublishSettings,
    PublishTarget,
)


@runtime_checkable
class SitePublisher(Protocol):
    """リリースを公開の先に出してもらう口（#74・#416）。設定は全部の本で共通。

    出すのは配布用のサイト Reading Room（別のリポジトリ。ADR 0066）。実装は
    delivery/adapters/reading_room.py。
    """

    def settings(self) -> PublishSettings: ...

    def save_settings(self, settings: PublishSettings) -> None: ...

    def publish(
        self,
        package: Path,
        manifest: ReleaseManifest,
        target: PublishTarget,
        *,
        timer: StepTimer | None = None,
    ) -> PublishCommit:
        """置き場のリリース package を、公開の先 target に出す（その本の行だけを替える）。

        前と同じ中身なら commit しない。timer があれば、段ごとの秒数をそこに足す（#312）。
        失敗したら PublishFailedError（何が失敗したかと、道具の出力）。出せなかったときは、
        公開の先の望む状態も元のまま。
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
