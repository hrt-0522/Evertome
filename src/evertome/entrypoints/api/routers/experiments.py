"""問題のセットと、実験の本をまとめて作る操作（#523、ADR 0098）。

モデルを比べるため、決まった要件書（問題のセット）から、組み合わせごとに実験の本を作り、
要件書を確定して計画のループを始める。実験の本は公開しない（#522）。
"""

import asyncio
from dataclasses import asdict

from fastapi import APIRouter, Response

from evertome.entrypoints import evaluating, experiments
from evertome.entrypoints.api.deps import Context
from evertome.entrypoints.api.problems import ApiProblem
from evertome.entrypoints.api.routers.evaluations import (
    evaluated_target,
    evaluations_of,
    scores_of,
    versioning_opener,
)
from evertome.entrypoints.api.schemas.books import BookInfo
from evertome.entrypoints.api.schemas.experiments import (
    ExperimentBookEvaluation,
    ExperimentComparison,
    ExperimentEvaluation,
    ExperimentLlmJobs,
    ExperimentRequest,
    ExperimentStarted,
    ModelCatalog,
    ProblemSetInfo,
    ProblemSetList,
    SkippedBook,
)
from evertome.entrypoints.api.schemas.jobs import JobInfo
from evertome.entrypoints.api.version import API_PREFIX
from evertome.evaluation.domain.problem_sets import (
    ProblemSet,
    ProblemSetError,
    ProblemSetMissingError,
)
from evertome.generation.domain.book import Book
from evertome.generation.domain.models import LINEUPS, freeze_models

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


@router.get("/experiment-models")
async def experiment_models(ctx: Context) -> ModelCatalog:
    """認証済みの候補、対応する役と既定の構成。"""
    candidates, errors = await ctx.discover()
    return ModelCatalog(
        candidates=list(candidates),
        errors=errors,
        defaults={k: v.models().as_dict() for k, v in LINEUPS.items()},
    )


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
        snapshots = {}
        if request.overrides:
            candidates, errors = asyncio.run(ctx.discover())
            for role, choice in request.overrides.items():
                if choice.provider in errors:
                    raise ValueError(f"{role}: {errors[choice.provider]}")
            snapshots = {
                name: freeze_models(name, request.overrides, candidates) for name in request.lineups
            }
        started = experiments.start_experiment(
            ctx.catalog,
            ctx.open_book,
            ctx.supervisor,
            problem_set,
            request.lineups,
            request.copies,
            simulate=request.simulate,
            start=request.start,
            snapshots=snapshots,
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


def experiment_books_or_404(ctx: Context, problem_set: str) -> list[Book]:
    found = evaluating.experiment_books(ctx.catalog.books(), problem_set)
    if not found:
        raise ApiProblem(
            404, "experiment_missing", f"この問題のセットの実験の本がありません：{problem_set}"
        )
    return found


@router.post("/experiments/{problem_set}:evaluate")
def evaluate_experiment(ctx: Context, problem_set: str) -> ExperimentEvaluation:
    """問題のセットの実験の本を、それぞれ最新の記録のバージョンで、機械の採点役で採点する（#536）。

    実験の本は公開しないので、公開の先は見ない。まだ記録がない本は skipped に入れる。
    """
    store = evaluations_of(ctx).store
    graded: list[ExperimentBookEvaluation] = []
    skipped: list[SkippedBook] = []
    for book in experiment_books_or_404(ctx, problem_set):
        try:
            evaluation = evaluating.evaluate_published_book(
                ctx.delivery, versioning_opener(ctx, book), book, store=store
            )
        except evaluating.NothingPublishedError as error:
            skipped.append(SkippedBook(book_id=book.id, reason=str(error)))
            continue
        graded.append(
            ExperimentBookEvaluation(
                book_id=book.id,
                target=evaluated_target(evaluation.target),
                release_id=evaluation.release_id,
                book_version=evaluation.book_version,
                rubric=evaluation.rubric,
                evaluator_version=evaluation.evaluator_version,
                scores=scores_of(evaluation.results),
            )
        )
    return ExperimentEvaluation(problem_set=problem_set, books=graded, skipped=skipped)


@router.post("/experiments/{problem_set}:evaluate-with-llm", status_code=202)
async def evaluate_experiment_with_llm(ctx: Context, problem_set: str) -> ExperimentLlmJobs:
    """問題のセットの実験の本ごとに、LLM の採点の仕事を始める（202。利用枠を使う）。

    採点役は本番の表の Opus に固定し、書き手のモデルは見せない。結果は本ごとの
    GET /books/{id}/evaluations で読む。LLM の採点役がつながっていなければ 503。
    """
    books = experiment_books_or_404(ctx, problem_set)
    if evaluations_of(ctx).dialog is None:
        raise ApiProblem(503, "llm_unavailable", "LLM の採点役を動かす Claude がつながっていません")
    jobs: list[JobInfo] = []
    skipped: list[SkippedBook] = []
    for book in books:
        if ctx.services(book).versioning.head() is None:
            reason = "実験の本に、まだ記録されたバージョンがありません"
            skipped.append(SkippedBook(book_id=book.id, reason=reason))
            continue
        params = {"target": evaluating.EXPERIMENT_TARGET}
        job = ctx.evaluation_jobs.start(book.id, "llm_evaluation", params, None)
        jobs.append(JobInfo.of_job(job, book.id))
    return ExperimentLlmJobs(problem_set=problem_set, jobs=jobs, skipped=skipped)


@router.get("/experiments/{problem_set}/comparison")
def compare_experiment(ctx: Context, problem_set: str) -> ExperimentComparison:
    """問題のセットの実験の本を、1 冊ずつと、モデルの組み合わせごとに並べて比べる（#524）。

    進み具合（関門を通った章・1 回目で通った章・試行の数）、使った量（トークン・時間）、
    最新の実験の採点（項目ごとの平均）。読むだけで、本も利用枠も使わない。
    """
    books = experiment_books_or_404(ctx, problem_set)
    store = evaluations_of(ctx).store
    compared = experiments.compare_experiment(
        problem_set,
        books,
        ctx.open_book,
        experiments.run_totals_in,
        store.runs,
    )
    return ExperimentComparison.model_validate(asdict(compared))
