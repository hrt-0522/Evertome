"""直すループの役が返す形（構造化した出力）。

直す役は実行フェーズの執筆と同じ報告（WriterReport）を返す。
2 つの検査役は、実行フェーズの判定（Review）に、修正項目が直ったかを足して返す。
"""

from pydantic import Field

from textbook_creator.book.write.schemas import Review

FIXER_REPORT = "RevisionFixerReport"
REVISION_CONTENT_REVIEW = "RevisionContentReview"
REVISION_CITATION_REVIEW = "RevisionCitationReview"


class RevisionReview(Review):
    item_resolved: bool = Field(
        description="修正項目の問題が直ったか（出典の検査は、差分の出典に問題がなければ true）"
    )
    item_note: str = Field(description="直ったと判断した根拠、または何が残っているか")

    @property
    def passed(self) -> bool:
        return super().passed and self.item_resolved
