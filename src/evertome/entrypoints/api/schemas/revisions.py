"""修正項目の型（#147）。状態・出どころ・種類の名前は domain/revisions.py の列挙と同じ。"""

from typing import Annotated, Literal

from pydantic import Field

from evertome.entrypoints.api.schemas.common import ApiModel
from evertome.generation.domain.revisions import Kind, Source, Status

# 人が画面で移せる先の状態（domain/revisions.py の ALLOWED_BY_HUMAN の移り先と同じ。
# 直し中・直した・要確認は直すループだけが付ける）
HumanStatus = Literal["candidate", "accepted", "declined"]

# 空白だけの文は受け付けない（サーバーは前後の空白を除いてから確かめる）。制御文字も「書いた」と
# 数えない（\s の中身が Python と JSON Schema の正規表現で違うので、制御文字を外してそろえる。
# schemas/books.py の NAME_PATTERN と同じ）
NOT_BLANK = r"[^\s\x00-\x1f\x7f-\x9f]"
PageId = Annotated[str, Field(min_length=1, max_length=64, pattern=NOT_BLANK)]
LONG_TEXT = 10_000


class RevisionHistoryEntry(ApiModel):
    time: str
    event: str = Field(description="足した・採用・見送り・書き直し・直した など")
    note: str
    event_code: str | None = Field(
        description="出来事の code（added・状態の名前・rewrite）。読めない前の記録は null（#466）"
    )
    event_values: dict[str, str] = Field(description="出来事の値（added は source）")
    note_code: str | None = Field(
        description="決まった文のメモの code（attempt・judged_accepted など）。中身のメモは null"
    )
    note_values: dict[str, str] = Field(description="メモの値（attempt は number、判断は reason）")


class Revision(ApiModel):
    """修正項目。直すときは etag を If-Match に入れる。"""

    id: str
    source: Source = Field(
        description="どこから来たか（あなた・チャット・読者・機械の検査・仕上げ）"
    )
    source_label: str
    status: Status = Field(
        description="候補・採用・見送りは人が、直し中・直した・要確認は直すループが付ける"
    )
    status_label: str
    kind: Kind = Field(description="fix：直す。rewrite：章を 1 つ、執筆役が書き直す")
    pages: list[str] = Field(description="直すページの ID（ch05、appB、index など）")
    location: str = Field(description="節の番号や、選んだ本文")
    problem: str = Field(description="何が問題か")
    request: str = Field(description="どう直してほしいか")
    quoted: bool = Field(description="problem が読者の書いた文そのままか")
    created_at: str
    updated_at: str
    attempts: int = Field(description="直すループが終えた試行の数")
    rewrite_base_attempt: int | None = Field(
        description="章を書き直す項目で、最初に書き直した章の試行の番号"
    )
    judged: bool = Field(description="振り分け役が見たか（読者と仕上げから届いた候補だけが使う）")
    ask: str = Field(
        description="2026-11-18 より前の振り分け役が、人に決めてほしいとしたこと（今は書かない）"
    )
    history: list[RevisionHistoryEntry]
    editable: bool = Field(description="人がページ・場所・頼み方を書き直せるか")
    next_statuses: list[HumanStatus] = Field(description="人が移せる状態")
    waiting: bool = Field(
        description="要確認のうち、章が直るのを待っているだけか（直れば Evertome が続きを進める）"
    )
    etag: str = Field(description="今の印（直すときに If-Match に入れる）")


class RevisionCounts(ApiModel):
    """状態ごとの数（一覧の区切りによらず、本の全部の修正項目を数える）。"""

    candidate: int
    accepted: int
    fixing: int
    fixed: int
    needs_human: int
    declined: int


class RevisionTarget(ApiModel):
    """修正項目で選べるページ（表紙・章・付録）。"""

    id: str
    label: str = Field(description="日本語の名前（表紙、第 1 章と題、付録 A と題）")
    kind: Literal["cover", "chapter", "appendix"] = Field(description="表紙・章・付録（#440）")
    number: str | None = Field(description="章の番号（1 から）か付録の文字（A から）。表紙は null")
    title: str | None = Field(description="章・付録の題（本の中身）。表紙は null")


class RevisionPage(ApiModel):
    """修正項目の一覧の 1 ページ（古い順）。"""

    items: list[Revision]
    next_cursor: str | None = Field(description="続きがあれば、次のページの cursor")
    counts: RevisionCounts
    pages: list[RevisionTarget] = Field(description="修正項目で選べるページ（設計書がなければ空）")


class RevisionCreate(ApiModel):
    """人が足す修正項目（はじめから採用）。kind が rewrite なら、pages は章か表紙を 1 つ。"""

    kind: Kind = "fix"
    pages: list[PageId] = Field(min_length=1, description="直すページの ID")
    problem: str = Field(pattern=NOT_BLANK, max_length=LONG_TEXT, description="何が問題か")
    request: str = Field(default="", max_length=LONG_TEXT, description="どう直してほしいか")
    location: str = Field(default="", max_length=LONG_TEXT, description="節の番号や、選んだ本文")


class RevisionUpdate(ApiModel):
    """送った項目だけを変える。中身を書き直してから状態を移す（全部を確かめてから 1 回で書く）。"""

    status: HumanStatus | None = Field(
        default=None, description="移す先（採用・見送り・候補に戻す。要確認から採用でやり直す）"
    )
    note: str = Field(default="", max_length=LONG_TEXT, description="状態を移す理由（経過に残す）")
    pages: list[PageId] | None = Field(default=None, min_length=1)
    location: str | None = Field(default=None, max_length=LONG_TEXT)
    request: str | None = Field(default=None, max_length=LONG_TEXT)
