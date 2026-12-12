"""本 1 冊のトレースの型（#349）。"""

from pydantic import Field

from textbook_creator.application.traces import TraceResult
from textbook_creator.entrypoints.api.schemas.chapters import ChapterRound
from textbook_creator.entrypoints.api.schemas.common import ApiModel
from textbook_creator.entrypoints.api.schemas.runs import Span


class TraceItem(ApiModel):
    """仕事の単位 1 つ（章の 1 試行・修正項目の 1 試行）の要約。"""

    id: str = Field(description="単位の ID（頭のスパンの ID）")
    book_id: str = Field(description="本の ID")
    book_name: str = Field(description="本の題")
    run_id: str = Field(description="単位を動かした実行")
    trace_id: str = Field(description="トレースの ID（#348 より前の記録では実行のトレース）")
    unit: str = Field(description="単位のグラフの名前（chapter・revision）")
    label: str = Field(description="画面に出す名前（例：ch02 の試行 1）")
    chapter_id: str | None = Field(description="章の ID（分からなければ null）")
    revision_id: str | None = Field(description="修正項目の ID（修正項目の試行だけ）")
    attempt: int | None = Field(description="試行の番号（分からなければ null）")
    rounds: int | None = Field(description="使った周の数（分からなければ null）")
    result: TraceResult = Field(description="合格・不合格・動いている・止めた・失敗")
    roles: list[str] = Field(description="動いた役")
    start_time: str
    end_time: str | None = Field(description="まだ動いていれば null")
    span_count: int = Field(ge=1, description="スパンの数")


class TracePage(ApiModel):
    """単位の一覧の 1 ページ（新しく始めた順）。"""

    items: list[TraceItem]
    next_cursor: str | None = Field(description="続きがあれば、次に cursor に渡す値")


class TraceDetail(ApiModel):
    """単位 1 つ：要約・スパン（頭と入れ子、始めた順）・章の試行なら周ごとの判定。"""

    trace: TraceItem
    spans: list[Span] = Field(
        description="終わったものと開いているもの。開いていれば end_time は null"
    )
    rounds: list[ChapterRound] = Field(description="この試行の周ごとの判定（章の試行だけ）")
