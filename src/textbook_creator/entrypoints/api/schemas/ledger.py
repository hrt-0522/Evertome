"""決めごと台帳の型（#147）。種類・状態の名前は domain/ledger.py の列挙と同じ。"""

from typing import Annotated

from pydantic import Field

from textbook_creator.domain.ledger import LedgerKind, LedgerStatus
from textbook_creator.entrypoints.api.schemas.common import ApiModel
from textbook_creator.entrypoints.api.schemas.revisions import NOT_BLANK

Phrase = Annotated[str, Field(max_length=1000)]


class LedgerConflict(ApiModel):
    """候補と矛盾する決定。"""

    id: str
    subject: str
    value: str
    reason: str


class LedgerEntry(ApiModel):
    """決めごと。直すときは etag を If-Match に入れる。"""

    id: str = Field(description="台帳の中の番号（L001 など）")
    kind: LedgerKind
    subject: str = Field(description="何についての決めごとか")
    value: str = Field(description="この本での正しい書き方・値")
    avoid: list[str] = Field(description="使ってはいけない言い方")
    basis: str = Field(description="根拠。資料のキーか URL、または決めた理由")
    decided_in: str = Field(description="決めた章の ID。計画で決めたものは「計画」")
    status: LedgerStatus = Field(
        description="decided：決定（機械の検査と役が守る）。candidate：候補。rejected：却下"
    )
    note: str = Field(description="自動の振り分けのメモ（却下や置き換えの理由）")
    conflicts: list[LedgerConflict] = Field(description="候補と矛盾する決定（候補でなければ空）")
    etag: str = Field(description="今の印（直すときに If-Match に入れる）")


class LedgerCounts(ApiModel):
    """状態ごとの数（一覧の区切りによらず、台帳の全部を数える）。"""

    decided: int
    candidate: int
    rejected: int


class LedgerEntryPage(ApiModel):
    """決めごとの一覧の 1 ページ（番号の順）。"""

    items: list[LedgerEntry]
    next_cursor: str | None = Field(description="続きがあれば、次のページの cursor")
    counts: LedgerCounts


class LedgerEntryUpdate(ApiModel):
    """候補を承認する前に直す（送った項目だけ）。決定は値の置き換え（:replace-value）で変える。"""

    subject: str | None = Field(default=None, max_length=1000)
    value: str | None = Field(default=None, pattern=NOT_BLANK, max_length=1000)
    avoid: list[Phrase] | None = None


class LedgerApproval(ApiModel):
    replace: bool = Field(
        default=False, description="矛盾する決定を取り消して（却下にして）承認する"
    )


class LedgerValueReplacement(ApiModel):
    """決定の値を差し替える。前の値は使ってはいけない言い方になり、本文をそろえる修正項目が足される。"""

    value: str = Field(pattern=NOT_BLANK, max_length=1000, description="新しい値")
    avoid: list[Phrase] | None = Field(
        default=None, description="使ってはいけない言い方（送らなければ今のまま）"
    )


class LedgerEntryChange(ApiModel):
    """決めごとを変えた結果。"""

    entry: LedgerEntry
    revisions_added: int = Field(description="本文をそろえるために足した修正項目（採用）の数")


class LedgerBulkApproval(ApiModel):
    approved: int = Field(description="承認した候補の数")
    held: int = Field(description="決定と矛盾して、承認せずに残した候補の数")
    revisions_added: int = Field(description="本文を直すために足した修正項目（採用）の数")


class LedgerTriage(ApiModel):
    summary: str = Field(description="振り分けの報告（人が読む一言）")
    revisions_added: int = Field(description="本文を直すために足した修正項目（採用）の数")
