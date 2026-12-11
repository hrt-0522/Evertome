"""公開に出ている本を、あとから採点する流れを組む（#343。docs/design/evaluation.md の移り方 3）。

生成・配布・評価の 3 つを知ってよいのは entrypoints だけ。

1. 配布：公開の先（本番 / テスト公開）に今出ているリリースと、本のバージョンを読む
2. 生成：約束 4 で、その本のバージョンの章を読む
   （application/artifacts.py。作業中のファイルは読まない）
3. 評価：物差しの項目ごとに採点役で採点し、約束 3 の評価の記録にする（evaluations/）
4. 観測：記録を OpenTelemetry の出来事として出す（送り先は entrypoints/telemetry.py）

採点は本を変えない。ループが動いていても止めずに採点できる。
"""

from collections.abc import Callable
from dataclasses import dataclass

from textbook_creator.application.artifacts import BookArtifactReader
from textbook_creator.contracts.evaluation import EvaluationResult
from textbook_creator.delivery.application.deployments import Delivery, current_release
from textbook_creator.delivery.domain.publishing import TARGET_LABELS, PublishTarget
from textbook_creator.domain.book import Book
from textbook_creator.domain.ports import BookVersioning
from textbook_creator.evaluations.adapters.artifacts import ArtifactChapterReader
from textbook_creator.evaluations.adapters.telemetry import OpenTelemetrySink
from textbook_creator.evaluations.application.grading import evaluator_version, grade_book_version
from textbook_creator.evaluations.domain.machine import MACHINE_RUBRIC, MachineGrader
from textbook_creator.evaluations.domain.ports import Grader, ResultSink
from textbook_creator.evaluations.domain.rubric import Rubric


class NothingPublishedError(Exception):
    """採点する公開の先に、まだ何も出ていない。"""


@dataclass(frozen=True)
class PublishedEvaluation:
    """公開の先に出ている本を 1 回採点した結果。"""

    target: PublishTarget
    release_id: str
    book_version: str
    rubric: str
    evaluator_version: str
    results: list[EvaluationResult]


def evaluate_published_book(
    delivery: Delivery,
    open_versioning: Callable[[str], BookVersioning | None],
    book: Book,
    target: PublishTarget = PublishTarget.PRODUCTION,
    grader: Grader | None = None,
    rubric: Rubric = MACHINE_RUBRIC,
    sink: ResultSink | None = None,
) -> PublishedEvaluation:
    """公開の先に今出ている本のバージョンを、章ごとに採点する。

    公開用の名前がないか、その公開の先に何も出ていなければ NothingPublishedError。
    """
    label = TARGET_LABELS[target]
    deployment = current_release(delivery, book.publish_slug, target) if book.publish_slug else None
    if deployment is None:
        raise NothingPublishedError(f"{label}に出ている本がありません（先に{label}してください）")
    grader = grader or MachineGrader()
    reader = ArtifactChapterReader(BookArtifactReader(open_versioning))
    results = grade_book_version(
        reader, grader, rubric, sink or OpenTelemetrySink(), book.id, deployment.book_version
    )
    return PublishedEvaluation(
        target=target,
        release_id=deployment.release_id,
        book_version=deployment.book_version,
        rubric=rubric.name,
        evaluator_version=evaluator_version(grader, rubric),
        results=results,
    )
