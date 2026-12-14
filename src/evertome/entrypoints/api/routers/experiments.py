"""問題のセットと、実験の本をまとめて作る操作（#523、ADR 0098）。

モデルを比べるため、決まった要件書（問題のセット）から、組み合わせごとに実験の本を作り、
要件書を確定して計画のループを始める。実験の本は公開しない（#522）。
"""

from fastapi import APIRouter, Response

from evertome.entrypoints import experiments
from evertome.entrypoints.api.deps import Context
from evertome.entrypoints.api.problems import ApiProblem
from evertome.entrypoints.api.schemas.books import BookInfo
from evertome.entrypoints.api.schemas.experiments import (
    ExperimentRequest,
    ExperimentStarted,
    ProblemSetInfo,
    ProblemSetList,
)
from evertome.entrypoints.api.version import API_PREFIX
from evertome.evaluation.domain.problem_sets import (
    ProblemSet,
    ProblemSetError,
    ProblemSetMissingError,
)

router = APIRouter()


def problem_set_info(problem_set: ProblemSet) -> ProblemSetInfo:
    return ProblemSetInfo(
        ref=problem_set.ref,
        title=problem_set.title,
        description=problem_set.description,
        digest=problem_set.digest,
    )


@router.get("/problem-sets")
def list_problem_sets(ctx: Context) -> ProblemSetList:
    """道具に同梱した問題のセット（モデルを比べるための決まった要件書）。"""
    return ProblemSetList(items=[problem_set_info(item) for item in ctx.problem_sets.list()])


@router.post("/experiments", status_code=201)
def start_experiment(
    ctx: Context, request: ExperimentRequest, response: Response
) -> ExperimentStarted:
    """問題のセットから、組み合わせごとに copies 冊の実験の本を作り、要件書を確定する。

    start なら計画のループを始める（利用枠を使う）。同じ実験の本がもうあれば、何も作らずに 409。
    問題のセットがなければ 404、書き換えられていれば 400。
    """
    try:
        problem_set = ctx.problem_sets.get(request.problem_set)
    except ProblemSetMissingError as error:
        raise ApiProblem(404, "problem_set_missing", str(error)) from error
    except ProblemSetError as error:
        raise ApiProblem(400, "invalid_problem_set", str(error)) from error
    try:
        started = experiments.start_experiment(
            ctx.catalog,
            ctx.open_book,
            ctx.supervisor,
            problem_set,
            request.lineups,
            request.copies,
            simulate=request.simulate,
            start=request.start,
        )
    except FileExistsError as error:
        raise ApiProblem(409, "experiment_exists", str(error)) from error
    except ValueError as error:
        raise ApiProblem(400, "invalid_experiment", str(error)) from error
    response.headers["Location"] = f"{API_PREFIX}/books?problem_set={problem_set.ref}"
    return ExperimentStarted(
        problem_set=problem_set_info(problem_set),
        books=[BookInfo.of(book.to_json()) for book in started.books],
    )
