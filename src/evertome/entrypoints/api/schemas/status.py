"""本をまたいだ状態の型（#379）。"""

from pydantic import Field

from evertome.delivery.domain.publishing import PublishTarget
from evertome.entrypoints.api.schemas.books import LatestRun, YourTurnItem
from evertome.entrypoints.api.schemas.common import ApiModel
from evertome.generation.application.status import BackupState, WaitKind
from evertome.generation.application.supervisor import Desired


class Wait(ApiModel):
    """本が待っているもの 1 つ。"""

    kind: WaitKind = Field(description="利用枠（quota）・あなたの番（person）・素材（assets）")
    label: str
    until: str | None = Field(description="戻る時刻（利用枠だけ）")
    reason: str | None = Field(description="待つわけ（利用枠だけ）")
    reason_code: str | None = Field(None, description="待つわけの code（#466）")
    reason_values: dict[str, str] = Field(default_factory=dict, description="待つわけの値")


class Place(ApiModel):
    """動いている実行の今のノード。"""

    graph: str
    node: str
    label: str = Field(description="ノードの名前")
    role: str | None = Field(description="エージェントのノードなら役の名前")
    chapter_id: str | None = Field(description="章の中なら章の ID")


class BackupFacts(ApiModel):
    """本の記録の控え（非公開の GitHub リポジトリ）の状態（#101）。"""

    state: BackupState = Field(
        description="未設定（none）・済み（ok）・送っていない記録あり（behind）・送れなかった（error）"
    )
    label: str
    last_push_at: str | None = Field(description="最後に送った時刻")
    unpushed: int = Field(description="まだ送っていない記録の数")
    error: str | None = Field(description="最後に送れなかった理由")


class PublishFacts(ApiModel):
    """公開の先 1 つに今出ているもの（#101）。"""

    target: PublishTarget
    label: str = Field(description="テスト公開・公開")
    deployed_at: str | None = Field(
        description="今出ているものを出した時刻（出していなければ null）"
    )
    book_version: str | None = Field(description="今出ている本のバージョン（記録の commit）")
    changes_since: int | None = Field(
        description="出したバージョンより新しい記録の数（公開したあとに直した数）"
    )


class BookStatusRow(ApiModel):
    """本 1 冊の状態の行。"""

    book_id: str
    title: str
    phase: str | None = Field(description="見ているフェーズ（読めなければ null）")
    phase_label: str | None
    desired: Desired | None
    alive: bool = Field(description="ループのプロセスが動いているか")
    latest_run: LatestRun | None
    place: Place | None = Field(description="動いていて、ノードの中にいるときだけ")
    waits: list[Wait]
    set_aside: int = Field(description="脇に置いた章（要確認）の数")
    your_turn: list[YourTurnItem]
    error: str | None = Field(description="本の状態を読めなかった理由")
    publish_slug: str | None = Field(description="公開用の名前（決めていなければ null）")
    backup: BackupFacts
    publish: list[PublishFacts] = Field(description="テスト公開・公開の順")


class StatusBoard(ApiModel):
    """本をまたいだ状態。"""

    items: list[BookStatusRow]
    your_turn: int = Field(description="全部の本のあなたの番の数（絞り込みにかかわらない）")
