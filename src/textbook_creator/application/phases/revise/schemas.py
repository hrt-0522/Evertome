"""直すループの役が返す形（構造化した出力）。

直す役は実行フェーズの執筆と同じ報告（WriterReport）を返す。
2 つの検査役は、実行フェーズの判定（Review）に、修正項目が直ったかを足して返す。
"""

from typing import Literal

from pydantic import BaseModel, Field

from textbook_creator.application.reports import Review

FIXER_REPORT = "RevisionFixerReport"


REVISION_CONTENT_REVIEW = "RevisionContentReview"


REVISION_CITATION_REVIEW = "RevisionCitationReview"


JUDGE_REPORT = "RevisionJudgeReport"


class RevisionReview(Review):
    item_resolved: bool = Field(
        description="修正項目の問題が直ったか（出典の検査は、差分の出典に問題がなければ true）"
    )
    item_note: str = Field(description="直ったと判断した根拠、または何が残っているか")

    @property
    def passed(self) -> bool:
        return super().passed and self.item_resolved


class Judgment(BaseModel):
    """振り分け役の、修正項目 1 件の判断。"""

    item_id: str = Field(description="修正項目の ID（r0001 の形）")
    decision: Literal["fix", "duplicate", "not_a_problem", "ask"] = Field(
        description=(
            "fix：あなたが直し方を決めた（採用して直すループに回す）。"
            "duplicate：ほかの項目と同じ問題。not_a_problem：確かめたら本のほうが正しい。"
            "ask：著者が決めること（候補に残す）"
        )
    )
    reason: str = Field(description="そう判断した根拠（確かめたファイルと箇所、資料）。1〜3 文")
    request: str = Field(
        default="",
        description=(
            "fix のとき：直す役がそのまま直せる具体的な頼み方（どのページのどこを、どう直すか）"
        ),
    )
    duplicate_of: str = Field(default="", description="duplicate のとき：同じ問題の項目の ID")
    ask: str = Field(
        default="",
        description=(
            "ask のとき：著者に決めてほしいこと。1 文の問い、案（2〜3 個。それぞれ何が変わるか）、"
            "あなたのおすすめとその理由"
        ),
    )


class JudgeReport(BaseModel):
    judgments: list[Judgment] = Field(description="渡した修正項目すべてについて 1 件ずつ")
