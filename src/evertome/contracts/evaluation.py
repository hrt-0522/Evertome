"""約束 3：評価の記録（docs/design/evaluation.md の「評価の記録の形」、ADR 0038）。

関門の判定（生成の基盤、ループの中）も、外からの採点（評価の基盤、ループの外）も同じ形で出す。
形は OpenTelemetry の出来事 gen_ai.evaluation.result に、採点役の種類とバージョン、採点した章の
バージョンの印（約束 1 のうち本・章・試行・周と、わかれば本のバージョン・設定のバージョン）を
足したもの。採点したスパンの出来事として出す（spans.jsonl と OpenTelemetry の両方に出る）。

生成 AI の規約はまだ「開発中」で名前が変わりうる。名前はここだけに書き、一覧にバージョンを付ける。
"""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

NAMES_VERSION = "1.0.0"
EVENT_NAME = "gen_ai.evaluation.result"

# OpenTelemetry の生成 AI の規約の名前
EVALUATION_NAME = "gen_ai.evaluation.name"
SCORE_VALUE = "gen_ai.evaluation.score.value"
SCORE_LABEL = "gen_ai.evaluation.score.label"
EXPLANATION = "gen_ai.evaluation.explanation"
# 本の言葉
EVALUATOR_KIND = "textbook.evaluator.kind"
EVALUATOR_VERSION = "textbook.evaluator.version"
BOOK_ID = "textbook.book.id"
CHAPTER_ID = "textbook.chapter.id"
ATTEMPT = "textbook.attempt"
ROUND = "textbook.round"
BOOK_VERSION = "textbook.book.git_version"
CONFIG_VERSION = "textbook.config.version"
NAMES = "textbook.evaluation.names_version"

# 理由は要約だけ（全文は本のフォルダの周ごとの記録に残す）
EXPLANATION_LIMIT = 1000


class EvaluatorKind(StrEnum):
    GATE = "gate"  # 関門（ループの中で、章を通してよいかを決める）
    EXTERNAL = "external"  # 外からの採点（ループの外で、道具が良くなったかを測る）


class ScoreLabel(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    NEEDS_HUMAN = "needs_human"


class ContractModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class EvaluationSubject(ContractModel):
    """採点したもの：どの本の、どの章の、どの試行・周か（約束 1 のバージョンの印）。"""

    book_id: str = Field(min_length=1)
    chapter_id: str = Field(min_length=1)
    attempt: int | None = Field(default=None, ge=1)
    round: int | None = Field(default=None, ge=1)
    book_version: str | None = Field(default=None, description="本の git のバージョン")
    config_version: str | None = Field(default=None, description="設定のバージョン")


class EvaluationResult(ContractModel):
    """評価の記録 1 件。"""

    name: str = Field(min_length=1, description="何を測ったか（物差しの項目）")
    score_label: ScoreLabel
    score_value: float | None = Field(default=None, ge=0, le=1, description="点（0〜1）")
    explanation: str = Field(default="", max_length=EXPLANATION_LIMIT)
    evaluator_kind: EvaluatorKind
    evaluator_version: str = Field(min_length=1, description="指示と物差しの指紋")
    subject: EvaluationSubject

    def to_attributes(self) -> dict[str, Any]:
        """出来事の属性（OpenTelemetry に入る形。値のないものは入れない）。"""
        attributes: dict[str, Any] = {
            EVALUATION_NAME: self.name,
            SCORE_LABEL: self.score_label.value,
            SCORE_VALUE: self.score_value,
            EXPLANATION: self.explanation,
            EVALUATOR_KIND: self.evaluator_kind.value,
            EVALUATOR_VERSION: self.evaluator_version,
            BOOK_ID: self.subject.book_id,
            CHAPTER_ID: self.subject.chapter_id,
            ATTEMPT: self.subject.attempt,
            ROUND: self.subject.round,
            BOOK_VERSION: self.subject.book_version,
            CONFIG_VERSION: self.subject.config_version,
            NAMES: NAMES_VERSION,
        }
        return {key: value for key, value in attributes.items() if value not in (None, "")}

    @classmethod
    def from_attributes(cls, attributes: dict[str, Any]) -> "EvaluationResult":
        """出来事の属性から読み戻す（観測の記録を読む側が使う）。"""
        return cls(
            name=attributes[EVALUATION_NAME],
            score_label=ScoreLabel(attributes[SCORE_LABEL]),
            score_value=attributes.get(SCORE_VALUE),
            explanation=attributes.get(EXPLANATION, ""),
            evaluator_kind=EvaluatorKind(attributes[EVALUATOR_KIND]),
            evaluator_version=attributes[EVALUATOR_VERSION],
            subject=EvaluationSubject(
                book_id=attributes[BOOK_ID],
                chapter_id=attributes[CHAPTER_ID],
                attempt=attributes.get(ATTEMPT),
                round=attributes.get(ROUND),
                book_version=attributes.get(BOOK_VERSION),
                config_version=attributes.get(CONFIG_VERSION),
            ),
        )


def summarize(text: str) -> str:
    """理由を、記録に入る長さにする（長ければ末尾を省く）。"""
    text = " ".join(text.split())
    if len(text) <= EXPLANATION_LIMIT:
        return text
    return text[: EXPLANATION_LIMIT - 1] + "…"
