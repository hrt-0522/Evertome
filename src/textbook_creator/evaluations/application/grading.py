"""章を採点する手順：物差しの項目ごとに採点役を呼び、外からの採点の記録にして出す。

採点役のバージョンは「採点役のバージョン＋物差しのバージョン」にする（どちらが変わっても、
点を比べられなくなるため）。1 つの項目で採点役が失敗しても、ほかの項目は採点し、失敗した項目は
点なしの「人の確認」として残す（黙って抜かさない）。
"""

import hashlib

from textbook_creator.contracts.evaluation import (
    EvaluationResult,
    EvaluationSubject,
    EvaluatorKind,
    ScoreLabel,
    summarize,
)
from textbook_creator.evaluations.domain.ports import (
    ChapterReader,
    ChapterToGrade,
    Grader,
    ResultSink,
)
from textbook_creator.evaluations.domain.rubric import Rubric


def evaluator_version(grader: Grader, rubric: Rubric) -> str:
    combined = f"{grader.version}:{rubric.version}"
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()[:12]


def grade_chapter(
    chapter: ChapterToGrade, grader: Grader, rubric: Rubric
) -> list[EvaluationResult]:
    subject = EvaluationSubject(
        book_id=chapter.book_id, chapter_id=chapter.chapter_id, book_version=chapter.book_version
    )
    version = evaluator_version(grader, rubric)
    results = []
    for criterion in rubric.criteria:
        try:
            grade = grader.grade(chapter, criterion)
            label, value, explanation = grade.label, grade.value, grade.explanation
        except Exception as error:  # 採点役の失敗は、その項目だけ人の確認にする
            label, value = ScoreLabel.NEEDS_HUMAN, None
            explanation = f"採点できなかった：{type(error).__name__}: {error}"
        results.append(
            EvaluationResult(
                name=criterion.name,
                score_label=label,
                score_value=value,
                explanation=summarize(explanation),
                evaluator_kind=EvaluatorKind.EXTERNAL,
                evaluator_version=version,
                subject=subject,
            )
        )
    return results


def grade_book_version(
    reader: ChapterReader,
    grader: Grader,
    rubric: Rubric,
    sink: ResultSink,
    book_id: str,
    book_version: str,
) -> list[EvaluationResult]:
    """本の 1 つのバージョンの章を全部採点し、記録を出す。"""
    results: list[EvaluationResult] = []
    for chapter_id in reader.chapter_ids(book_id, book_version):
        chapter = reader.read_chapter(book_id, book_version, chapter_id)
        chapter_results = grade_chapter(chapter, grader, rubric)
        sink.emit(chapter_results)
        results += chapter_results
    return results
