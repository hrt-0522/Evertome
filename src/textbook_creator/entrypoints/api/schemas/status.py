"""本をまたいだ状態の型（#379）。"""

from pydantic import Field

from textbook_creator.application.status import WaitKind
from textbook_creator.application.supervisor import Desired
from textbook_creator.entrypoints.api.schemas.books import LatestRun, YourTurnItem
from textbook_creator.entrypoints.api.schemas.common import ApiModel


class Wait(ApiModel):
    """本が待っているもの 1 つ。"""

    kind: WaitKind = Field(description="利用枠（quota）・あなたの番（person）・素材（assets）")
    label: str
    until: str | None = Field(description="戻る時刻（利用枠だけ）")
    reason: str | None = Field(description="待つわけ（利用枠だけ）")


class Place(ApiModel):
    """動いている実行の今のノード。"""

    graph: str
    node: str
    label: str = Field(description="ノードの名前")
    role: str | None = Field(description="エージェントのノードなら役の名前")
    chapter_id: str | None = Field(description="章の中なら章の ID")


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


class StatusBoard(ApiModel):
    """本をまたいだ状態。"""

    items: list[BookStatusRow]
    your_turn: int = Field(description="全部の本のあなたの番の数（絞り込みにかかわらない）")
