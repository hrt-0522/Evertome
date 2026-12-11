"""配布の基盤が外とつながる口（docs/design/delivery.md）。実装は delivery/adapters。"""

from pathlib import Path
from typing import Protocol, runtime_checkable

from textbook_creator.common.timing import StepTimer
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
