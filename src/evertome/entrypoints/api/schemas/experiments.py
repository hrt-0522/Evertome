"""問題のセットと実験の本の API の型（#523）。"""

from pydantic import Field

from evertome.entrypoints.api.schemas.books import BookInfo, ModelLineupName
from evertome.entrypoints.api.schemas.common import ApiModel
from evertome.entrypoints.api.schemas.evaluations import PublishedEvaluation
from evertome.entrypoints.api.schemas.jobs import JobInfo
from evertome.entrypoints.experiments import MAX_COPIES

PROBLEM_SET_REF = r"^[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?@[1-9][0-9]{0,3}$"


class ProblemSetInfo(ApiModel):
    ref: str = Field(description="<id>@<バージョン>（例：git-basics@1）")
    title: str
    description: str
    digest: str = Field(description="中身の指紋（SHA-256）。使ったバージョンは書き換えない")


class ProblemSetList(ApiModel):
    items: list[ProblemSetInfo]


class ExperimentRequest(ApiModel):
    """問題のセットから、モデルの組み合わせごとに実験の本を作る。"""

    problem_set: str = Field(
        pattern=PROBLEM_SET_REF, description="問題のセット（<id>@<バージョン>）"
    )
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
