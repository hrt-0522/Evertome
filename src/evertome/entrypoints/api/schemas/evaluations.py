"""評価（外からの採点）の型（#343）。記録の形は約束 3（contracts/evaluation.py）に合わせる。"""

from typing import Literal

from pydantic import Field

from evertome.contracts.evaluation import ScoreLabel
from evertome.delivery.domain.publishing import PublishTarget
from evertome.entrypoints.api.schemas.common import ApiModel
from evertome.entrypoints.api.schemas.versions import VersionProgress

# 採点した先：公開の先（production・preview）か、実験の本の最新の記録（experiment。#536）
EvaluatedTarget = Literal["production", "preview", "experiment"]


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
    """公開の先に出ている本（実験の本なら最新の記録）を 1 回採点した結果。"""

    target: EvaluatedTarget
    release_id: str = Field(description="採点したリリース（約束 5）。実験の本は空")
    book_version: str = Field(description="採点した本のバージョン（記録の commit）")
    rubric: str = Field(description="使った物差しの名前")
    evaluator_version: str = Field(description="採点役と物差しの指紋。違えば点を比べない")
    scores: list[EvaluationScore]


class CriterionSummary(ApiModel):
    """物差しの項目 1 つの、本全体のまとめ。"""

    name: str = Field(description="物差しの項目")
    description: str = Field(description="基準の文面")
    passed: int = Field(description="合格した章の数")
    graded: int = Field(description="点が付いた章の数")
    average: float | None = Field(description="点の平均（0〜1）。点が付いた章がなければ空")


class PreviewConditions(ApiModel):
    """テスト公開に出ている本のバージョンの、公開の条件（見せるだけで、公開は止めない）。"""

    release_id: str = Field(description="テスト公開に出ているリリース")
    book_version: str = Field(description="そのリリースの本のバージョン")
    progress: VersionProgress
    rubric: str = Field(description="使った物差しの名前")
    evaluator_version: str = Field(description="採点役と物差しの指紋")
    criteria: list[CriterionSummary]


class PublishConditions(ApiModel):
    """「公開」で上げるものの条件。テスト公開にまだ何も出ていなければ preview は空。"""

    preview: PreviewConditions | None


class EvaluationRun(ApiModel):
    """残してある採点の 1 回（物差しごとに、いちばん新しいもの）。"""

    id: str
    target: EvaluatedTarget
    release_id: str
    book_version: str = Field(description="採点した本のバージョン")
    rubric: str = Field(description="使った物差しの名前")
    evaluator_version: str = Field(description="採点役と物差しの指紋。違えば点を比べない")
    started_at: str
    finished_at: str
    scores: list[EvaluationScore]


class ScorePoint(ApiModel):
    """採点の 1 回・物差しの項目 1 つの、本全体のまとめ（点の推移の 1 点。#506）。"""

    run_id: str
    rubric: str = Field(description="使った物差しの名前")
    name: str = Field(description="物差しの項目")
    finished_at: str
    book_version: str = Field(description="採点した本のバージョン")
    chapters: int = Field(ge=0, description="採点した章の数")
    scored: int = Field(ge=0, description="点が付いた章の数（needs_human は数えない）")
    passed: int = Field(ge=0, description="合格した章の数")
    mean_score: float | None = Field(description="点が付いた章の平均（0〜1）。なければ null")


class ScoreTrend(ApiModel):
    """本の採点の記録を、採点の 1 回 × 物差しの項目ごとにまとめたもの（終えた順）。"""

    points: list[ScorePoint]


class Evaluations(ApiModel):
    """本の採点の記録と、LLM の採点の仕事の様子。"""

    runs: list[EvaluationRun] = Field(description="物差しごとに、いちばん新しい採点")
    llm_available: bool = Field(description="LLM の採点役を動かせるか（アプリのログインを使う）")
    llm_running: bool = Field(description="LLM の採点が動いている途中か")
    llm_error: str | None = Field(description="最後の LLM の採点が失敗していれば、その理由")
