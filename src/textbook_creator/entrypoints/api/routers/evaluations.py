"""評価（外からの採点）の操作（#343。docs/design/evaluation.md の移り方 3）。

公開の先に今出ている本を、あとから採点する。採点は本を変えないので If-Match は要らない。
結果は OpenTelemetry の出来事（約束 3）にも出す。画面に出すのは移り方 4。
"""

from fastapi import APIRouter

from textbook_creator.entrypoints import evaluating
from textbook_creator.entrypoints.api.deps import Context
from textbook_creator.entrypoints.api.problems import ApiProblem
from textbook_creator.entrypoints.api.schemas.evaluations import (
    EvaluateRequest,
    EvaluationScore,
    PublishedEvaluation,
)

router = APIRouter()


@router.post("/books/{book_id}:evaluate")
def evaluate_book(ctx: Context, book_id: str, request: EvaluateRequest) -> PublishedEvaluation:
    """公開の先に今出ている本のバージョンを、機械の採点役で章ごとに採点する。

    その公開の先にまだ何も出ていなければ 400。
    """
    book = ctx.book_or_404(book_id)

    def open_versioning(wanted: str):
        return ctx.services(book).versioning if wanted == book.id else None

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
