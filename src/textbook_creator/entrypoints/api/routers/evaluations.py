"""評価（外からの採点）の操作（#343。docs/design/evaluation.md の移り方 3）。

公開の先に今出ている本を、あとから採点する。採点は本を変えないので If-Match は要らない。
結果は OpenTelemetry の出来事（約束 3）にも出す。画面に出すのは移り方 4。
"""

from collections.abc import Callable

from fastapi import APIRouter

from textbook_creator.domain.book import Book
from textbook_creator.domain.ports import BookVersioning
from textbook_creator.entrypoints import evaluating
from textbook_creator.entrypoints.api.deps import Context
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.evaluations import (
    CriterionSummary,
    EvaluateRequest,
    EvaluationScore,
    PreviewConditions,
    PublishConditions,
    PublishedEvaluation,
)
from textbook_creator.entrypoints.api.schemas.versions import VersionProgress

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
            ctx.delivery, open_versioning, book, request.target
        )
    except evaluating.NothingPublishedError as error:
        raise ApiProblem(400, "nothing_published", str(error)) from error
    return PublishedEvaluation(
        target=evaluation.target,
        release_id=evaluation.release_id,
        book_version=evaluation.book_version,
        rubric=evaluation.rubric,
        evaluator_version=evaluation.evaluator_version,
        scores=[
            EvaluationScore(
                chapter_id=result.subject.chapter_id,
                name=result.name,
                score_label=result.score_label,
                score_value=result.score_value,
                explanation=result.explanation,
            )
            for result in evaluation.results
        ],
    )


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
