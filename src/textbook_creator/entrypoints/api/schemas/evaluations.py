"""評価（外からの採点）の型（#343）。記録の形は約束 3（contracts/evaluation.py）に合わせる。"""

from pydantic import Field

from textbook_creator.contracts.evaluation import ScoreLabel
from textbook_creator.delivery.domain.publishing import PublishTarget
from textbook_creator.entrypoints.api.schemas.common import ApiModel


class EvaluateRequest(ApiModel):
    target: PublishTarget = Field(
        default=PublishTarget.PRODUCTION,
        description="採点する公開の先。production は公開、preview はテスト公開に今出ている本",
    )


class EvaluationScore(ApiModel):
    """章 1 つ・物差しの項目 1 つの点（約束 3 の評価の記録）。"""

    chapter_id: str
    name: str = Field(description="物差しの項目")
    score_label: ScoreLabel = Field(description="pass・fail・needs_human（点を付けられなかった）")
    score_value: float | None = Field(description="基準にどれだけ届いたか（0〜1）")
    explanation: str = Field(description="測った数や理由")


class PublishedEvaluation(ApiModel):
    """公開の先に出ている本を 1 回採点した結果。"""

    target: PublishTarget
    release_id: str = Field(description="採点したリリース（約束 5）")
    book_version: str = Field(description="採点した本のバージョン（記録の commit）")
    rubric: str = Field(description="使った物差しの名前")
    evaluator_version: str = Field(description="採点役と物差しの指紋。違えば点を比べない")
    scores: list[EvaluationScore]
