"""問題のセットと実験の本の API の型（#523）。"""

from pydantic import Field

from evertome.entrypoints.api.schemas.books import BookInfo, ModelLineupName
from evertome.entrypoints.api.schemas.common import ApiModel
from evertome.entrypoints.api.schemas.evaluations import PublishedEvaluation
from evertome.entrypoints.api.schemas.jobs import JobInfo
from evertome.entrypoints.experiments import MAX_COPIES, Measurements
from evertome.generation.domain.models import Candidate, Choice, Resolved

PROBLEM_SET_REF = r"^[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?@[1-9][0-9]{0,3}$"


class ProblemSetInfo(ApiModel):
    ref: str = Field(description="<id>@<バージョン>（例：git-basics@1）")
    title: str
    description: str
    digest: str = Field(description="中身の指紋（SHA-256）。使ったバージョンは書き換えない")


class ProblemSetList(ApiModel):
    items: list[ProblemSetInfo]


class ModelCatalog(ApiModel):
    candidates: list[Candidate]
    defaults: dict[str, dict[str, str]]
    errors: dict[str, str]


class ExperimentRequest(ApiModel):
    """問題のセットから、モデルの組み合わせごとに実験の本を作る。"""

    problem_set: str = Field(
        pattern=PROBLEM_SET_REF, description="問題のセット（<id>@<バージョン>）"
    )
    overrides: dict[str, Choice] = Field(default_factory=dict, max_length=14)
    lineups: list[ModelLineupName] = Field(
        min_length=1, max_length=5, description="比べるモデルの組み合わせ（重ねない）"
    )
    copies: int = Field(
        default=2,
        ge=1,
        le=MAX_COPIES,
        description="組み合わせごとに作る冊数。LLM の答えは揺れるので 2 以上をすすめる",
    )
    simulate: bool = Field(default=False, description="作り物のセッションで動かす")
    start: bool = Field(default=True, description="作ったらすぐ計画のループを始める")


class ExperimentStarted(ApiModel):
    problem_set: ProblemSetInfo
    books: list[BookInfo]


class SkippedBook(ApiModel):
    book_id: str
    reason: str


class ExperimentBookEvaluation(PublishedEvaluation):
    """実験の本 1 冊を、最新の記録のバージョンで採点した結果。"""

    book_id: str


class ExperimentEvaluation(ApiModel):
    """問題のセットの実験の本を、機械の採点役で 1 冊ずつ採点した結果。"""

    problem_set: str
    books: list[ExperimentBookEvaluation]
    skipped: list[SkippedBook] = Field(description="採点しなかった本（まだ記録がない など）")


class ExperimentLlmJobs(ApiModel):
    """問題のセットの実験の本ごとに始めた、LLM の採点の仕事。"""

    problem_set: str
    jobs: list[JobInfo]
    skipped: list[SkippedBook] = Field(description="仕事を始めなかった本（まだ記録がない など）")


class CriterionScore(ApiModel):
    rubric: str = Field(description="物差しの名前")
    name: str = Field(description="物差しの項目")
    average: float | None = Field(description="点の平均（0〜1）。点が付いた章がなければ空")
    graded: int = Field(description="点が付いた章の数")


class BookComparison(ApiModel):
    """実験の本 1 冊の、進み具合・使った量・採点（最新の実験の採点）。"""

    book_id: str
    model_lineup: str
    writing_model: str = Field(description="書く役（計画・執筆・仕上げ）のモデル")
    chapters: int
    passed: int
    set_aside: int = Field(description="上限まで不合格で脇に置いた章")
    first_try_passed: int = Field(description="1 回目の試行で関門を通った章")
    attempts: int = Field(description="終えた試行の合計")
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_creation_tokens: int
    cost_usd: float = Field(
        description="使った量を API の値段にした目安（サブスクなので支払いではない）"
    )
    agent_seconds: float = Field(description="エージェントが動いた時間の合計")
    wait_seconds: float = Field(description="利用枠などを待った時間の合計")
    agent_errors: int
    scored_version: str = Field(description="採点した本のバージョン（採点がなければ空）")
    scores: list[CriterionScore]
    configuration: str
    simulate: bool
    models: dict[str, str]
    overrides: dict[str, Resolved]
    evaluators: dict[str, str]
    measurements: Measurements
    different_roles: list[str]


class LineupComparison(ApiModel):
    """組み合わせ 1 つのまとめ。割合は、組み合わせの本の章を全部足してから割る。"""

    model_lineup: str
    writing_model: str
    books: int
    passed_ratio: float | None = Field(description="関門を通った章の割合")
    first_try_ratio: float | None = Field(description="1 回目で関門を通った章の割合")
    attempts_per_passed: float | None = Field(description="通った章 1 つあたりの試行の数")
    input_tokens_mean: float
    output_tokens_mean: float
    cost_usd_mean: float
    agent_seconds_mean: float
    scores: list[CriterionScore]
    configuration: str
    simulate: bool
    models: dict[str, str]
    overrides: dict[str, Resolved]
    evaluators: dict[str, str]
    measurements: Measurements
    different_roles: list[str]


class ExperimentComparison(ApiModel):
    problem_set: str
    books: list[BookComparison]
    lineups: list[LineupComparison]
