"""評価（外からの採点）の操作（#343・#346。docs/design/evaluation.md の移り方 3）。

公開の先に今出ている本を、あとから採点する。採点は本を変えないので If-Match は要らない。
結果は評価の基盤の置き場に残し、OpenTelemetry の出来事（約束 3）にも出す。

- 機械の採点（:evaluate）はすぐ終わるので、その場で答える
- LLM の採点（:evaluate-with-llm）は利用枠を使い数分かかるので、仕事（202）にする。本人の決定で、
  本番と同じサブスクで押したときだけ動かす（2026-12-11）
"""

from collections.abc import Callable, Iterable
from dataclasses import asdict
from typing import cast, get_args

from fastapi import APIRouter, Response

from evertome.contracts.evaluation import EvaluationResult
from evertome.delivery.application.deployments import current_release
from evertome.entrypoints import evaluating
from evertome.entrypoints.api.deps import Context
from evertome.entrypoints.api.problems import ApiProblem
from evertome.entrypoints.api.schemas.evaluations import (
    CriterionSummary,
    EvaluatedTarget,
    EvaluateRequest,
    EvaluationRun,
    Evaluations,
    EvaluationScore,
    PreviewConditions,
    PublishConditions,
    PublishedEvaluation,
    ScorePoint,
    ScoreTrend,
)
from evertome.entrypoints.api.schemas.jobs import IdempotencyKey, JobInfo
from evertome.entrypoints.api.schemas.versions import VersionProgress
from evertome.evaluation.domain.runs import latest_by_rubric
from evertome.generation.domain.book import Book
from evertome.generation.domain.ports import BookVersioning

router = APIRouter()


def versioning_opener(ctx: Context, book: Book) -> Callable[[str], BookVersioning | None]:
    def open_versioning(wanted: str) -> BookVersioning | None:
        return ctx.services(book).versioning if wanted == book.id else None

    return open_versioning


@router.post("/books/{book_id}:evaluate")
def evaluate_book(ctx: Context, book_id: str, request: EvaluateRequest) -> PublishedEvaluation:
    """公開の先に今出ている本のバージョンを、機械の採点役で章ごとに採点する。

    その公開の先にまだ何も出ていなければ 400。
    """
    book = ctx.book_or_404(book_id)
    open_versioning = versioning_opener(ctx, book)
    try:
        evaluation = evaluating.evaluate_published_book(
            ctx.delivery, open_versioning, book, request.target, store=evaluations_of(ctx).store
        )
    except evaluating.NothingPublishedError as error:
        raise ApiProblem(400, "nothing_published", str(error)) from error
    return PublishedEvaluation(
        target=evaluated_target(evaluation.target),
        release_id=evaluation.release_id,
        book_version=evaluation.book_version,
        rubric=evaluation.rubric,
        evaluator_version=evaluation.evaluator_version,
        scores=scores_of(evaluation.results),
    )


def evaluated_target(target: str) -> EvaluatedTarget:
    """記録の target（文字）を API の型にする。知らない値なら ValueError（記録が壊れている）。"""
    if target not in get_args(EvaluatedTarget):
        raise ValueError(f"採点の記録の target が知らない値です：{target}")
    return cast(EvaluatedTarget, target)


def evaluations_of(ctx: Context) -> evaluating.Evaluations:
    assert ctx.evaluations is not None  # create_app が必ず入れる
    return ctx.evaluations


def scores_of(results: Iterable[EvaluationResult]) -> list[EvaluationScore]:
    return [
        EvaluationScore(
            chapter_id=result.subject.chapter_id,
            name=result.name,
            score_label=result.score_label,
            score_value=result.score_value,
            explanation=result.explanation,
        )
        for result in results
    ]


@router.post("/books/{book_id}:evaluate-with-llm", status_code=202)
async def evaluate_book_with_llm(
    ctx: Context,
    book_id: str,
    request: EvaluateRequest,
    response: Response,
    idempotency_key: IdempotencyKey = "",
) -> JobInfo:
    """公開の先に今出ている本を、LLM の採点役で章ごとに採点する仕事を始める（202）。

    利用枠を使う（アプリのログイン。本番と同じサブスク）。結果は GET /evaluations で読む。
    その公開の先に何も出ていなければ 400、LLM の採点役がつながっていなければ 503、
    前の LLM の採点が動いていれば 409。
    """
    book = ctx.book_or_404(book_id)
    evaluations = evaluations_of(ctx)
    if evaluations.dialog is None:
        raise ApiProblem(503, "llm_unavailable", "LLM の採点役を動かす Claude がつながっていません")
    if book.experiment:
        # 実験の本は公開しないので、最新の記録を採点する（#536）
        if ctx.services(book).versioning.head() is None:
            raise ApiProblem(
                400, "nothing_published", "実験の本に、まだ記録されたバージョンがありません"
            )
        params = {"target": evaluating.EXPERIMENT_TARGET}
    elif not book.publish_slug or (
        current_release(ctx.delivery, book.publish_slug, request.target) is None
    ):
        raise ApiProblem(
            400, "nothing_published", "その公開の先に出ている本がありません（先に出してください）"
        )
    else:
        params = {"target": request.target.value}
    job = ctx.evaluation_jobs.start(book.id, "llm_evaluation", params, idempotency_key or None)
    info = JobInfo.of_job(job, book.id)
    response.headers["Location"] = info.location
    return info


@router.get("/books/{book_id}/evaluations")
def get_evaluations(ctx: Context, book_id: str) -> Evaluations:
    """残してある採点のうち、物差しごとにいちばん新しい 1 回と、LLM の採点の仕事の様子。"""
    book = ctx.book_or_404(book_id)
    evaluations = evaluations_of(ctx)
    runs = latest_by_rubric(evaluations.store.runs(book.id))
    return Evaluations(
        runs=[
            EvaluationRun(
                id=run.id,
                target=evaluated_target(run.target),
                release_id=run.release_id,
                book_version=run.book_version,
                rubric=run.rubric,
                evaluator_version=run.evaluator_version,
                started_at=run.started_at,
                finished_at=run.finished_at,
                scores=scores_of(run.results),
            )
            for run in runs
        ],
        llm_available=evaluations.dialog is not None,
        llm_running=ctx.evaluation_jobs.busy(book.id),
        llm_error=ctx.evaluation_jobs.error(book.id),
    )


@router.get("/books/{book_id}/evaluations/trend")
def get_score_trend(ctx: Context, book_id: str) -> ScoreTrend:
    """残してある採点を、採点の 1 回 × 物差しの項目ごとにまとめた点の推移（終えた順。#506）。

    記録をその場で DuckDB で読む（ADR 0092）。evaluator_version の違う回どうしは点を比べない。
    """
    book = ctx.book_or_404(book_id)
    points = evaluations_of(ctx).score_trend(book.id)
    return ScoreTrend(points=[ScorePoint(**asdict(point)) for point in points])


@router.get("/books/{book_id}/publish-conditions")
def get_publish_conditions(ctx: Context, book_id: str) -> PublishConditions:
    """「公開」で上げるもの（テスト公開に今出ているもの）の条件（#321）。

    そのバージョンの進み具合（関門を通った章・脇に置いた章・まだの章・仕上げ）と、機械の採点の
    まとめ。見せるだけで、公開は止めない。テスト公開にまだ何も出ていなければ preview は空。
    """
    book = ctx.book_or_404(book_id)
    conditions = evaluating.publish_conditions(ctx.delivery, versioning_opener(ctx, book), book)
    if conditions is None:
        return PublishConditions(preview=None)
    return PublishConditions(
        preview=PreviewConditions(
            release_id=conditions.release_id,
            book_version=conditions.book_version,
            progress=VersionProgress.of(conditions.progress.model_dump(mode="json")),
            rubric=conditions.rubric,
            evaluator_version=conditions.evaluator_version,
            criteria=[
                CriterionSummary(
                    name=item.name,
                    description=item.description,
                    passed=item.passed,
                    graded=item.graded,
                    average=item.average,
                )
                for item in conditions.criteria
            ],
        )
    )
