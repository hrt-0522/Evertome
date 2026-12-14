"""章の一覧と章 1 つの詳細の型（#359）。"""

from pydantic import Field

from evertome.entrypoints.api.schemas.common import ApiModel, NoteValue
from evertome.entrypoints.api.schemas.revisions import Revision
from evertome.generation.domain.book import ChapterStatus


class ChapterItem(ApiModel):
    """章 1 つの今の様子（write/progress.json）。"""

    id: str = Field(description="章の ID（ch01 など）")
    title: str = Field(description="章の題")
    part_id: str = Field(description="部の ID")
    status: ChapterStatus = Field(description="合格・要確認・これから")
    status_label: str = Field(description="画面に出す状態の名前（素材待ちを含む）")
    attempts: int = Field(ge=0, description="終えた試行の数")
    note: str = Field(description="最後の結果")
    note_code: str | None = Field(
        default=None, description="最後の結果の言い方（決まった文のとき。画面が言い直す。#470）"
    )
    note_values: dict[str, NoteValue] = Field(default_factory=dict, description="差し込む値")
    waiting_for: list[str] = Field(description="まだ置かれていない素材の ID")
    page: bool = Field(description="成果物（site/）に章のページがあるか")


class ChapterCountsAll(ApiModel):
    """状態ごとの章の数（絞り込みによらず本の全部）。waiting は todo のうち素材待ち。"""

    passed: int
    needs_human: int
    todo: int
    waiting: int


class ChapterPage(ApiModel):
    """章の一覧の 1 ページ（設計書の並び順）。"""

    items: list[ChapterItem]
    counts: ChapterCountsAll
    next_cursor: str | None = Field(description="続きがあれば、次に cursor に渡す値")


class ReviewFinding(ApiModel):
    """合格を止めた指摘 1 つ。"""

    location: str = Field(description="場所（節・図・ファイルと行）")
    problem: str = Field(description="何が問題か")
    fix: str = Field(description="直し方")


class RoundReview(ApiModel):
    """検査役の判定かコードの検証の結果。"""

    passed: bool
    summary: str = Field(description="要約（ないときは空）")
    errors: list[ReviewFinding] = Field(description="合格を止めた指摘")


class ChapterRound(ApiModel):
    """周 1 つの記録（write/rounds/<章>/<試行>-<周>/）。判定がまだなければ null。"""

    attempt: int = Field(ge=1, description="試行")
    round: int = Field(ge=1, description="周")
    writer_summary: str = Field(description="執筆役の要約")
    content: RoundReview | None = Field(description="内容の検査")
    citations: RoundReview | None = Field(description="出典の検査")
    verify: RoundReview | None = Field(description="コードの検証（入れた本だけ）")


class ChapterDetail(ApiModel):
    """章 1 つ：今の様子、周ごとの判定、この章を直す修正項目。"""

    chapter: ChapterItem
    rounds: list[ChapterRound] = Field(description="試行と周の順")
    revisions: list[Revision] = Field(description="この章を直す修正項目（古い順）")
