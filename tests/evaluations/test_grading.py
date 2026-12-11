"""評価の基盤：物差しと、章を採点する手順（evaluations/。#339）。"""

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from textbook_creator.contracts.evaluation import (
    EVENT_NAME,
    EvaluationResult,
    EvaluatorKind,
    ScoreLabel,
)
from textbook_creator.evaluations.adapters.telemetry import OpenTelemetrySink
from textbook_creator.evaluations.application.grading import (
    evaluator_version,
    grade_book_version,
)
from textbook_creator.evaluations.domain.ports import (
    ChapterReader,
    ChapterToGrade,
    Grade,
    Grader,
    ResultSink,
)
from textbook_creator.evaluations.domain.rubric import Criterion, Rubric

RUBRIC = Rubric(
    "技術書",
    (
        Criterion("accuracy", "書いてあることが正しい"),
        Criterion("clarity", "初めて読む人にわかる"),
    ),
)


class Chapters:
    def __init__(self) -> None:
        self.texts = {"ch01": "# 1 章\n\n本文", "ch02": "# 2 章\n\n本文"}

    def chapter_ids(self, book_id: str, book_version: str) -> list[str]:
        return sorted(self.texts)

    def read_chapter(self, book_id: str, book_version: str, chapter_id: str) -> ChapterToGrade:
        return ChapterToGrade(book_id, book_version, chapter_id, chapter_id, self.texts[chapter_id])


class LengthGrader:
    """作り物の採点役：clarity だけ落とす。ch02 の accuracy では失敗する。"""

    version = "fake-1"

    def grade(self, chapter: ChapterToGrade, criterion: Criterion) -> Grade:
        if chapter.chapter_id == "ch02" and criterion.name == "accuracy":
            raise RuntimeError("採点役が答えなかった")
        if criterion.name == "clarity":
            return Grade(ScoreLabel.FAIL, 0.4, "用語の説明がない")
        return Grade(ScoreLabel.PASS, 0.9)


class Collected:
    def __init__(self) -> None:
        self.results: list[EvaluationResult] = []

    def emit(self, results: list[EvaluationResult]) -> None:
        self.results += results


def test_the_parts_keep_their_promises():
    assert isinstance(Chapters(), ChapterReader)
    assert isinstance(LengthGrader(), Grader)
    assert isinstance(Collected(), ResultSink)
    assert isinstance(OpenTelemetrySink(), ResultSink)


def test_a_book_version_is_graded_chapter_by_chapter():
    sink = Collected()
    results = grade_book_version(Chapters(), LengthGrader(), RUBRIC, sink, "llm-intro", "abc1234")
    assert sink.results == results
    summary = {(r.subject.chapter_id, r.name): (r.score_label, r.score_value) for r in results}
    assert summary == {
        ("ch01", "accuracy"): (ScoreLabel.PASS, 0.9),
        ("ch01", "clarity"): (ScoreLabel.FAIL, 0.4),
        # 採点役が失敗した項目は、黙って抜かさずに人の確認として残す
        ("ch02", "accuracy"): (ScoreLabel.NEEDS_HUMAN, None),
        ("ch02", "clarity"): (ScoreLabel.FAIL, 0.4),
    }
    for result in results:
        assert result.evaluator_kind is EvaluatorKind.EXTERNAL
        assert result.evaluator_version == evaluator_version(LengthGrader(), RUBRIC)
        assert (result.subject.book_id, result.subject.book_version) == ("llm-intro", "abc1234")
    failed = next(r for r in results if r.score_label is ScoreLabel.NEEDS_HUMAN)
    assert "答えなかった" in failed.explanation


def test_the_rubric_version_follows_its_wording():
    reworded = Rubric(
        "技術書",
        (Criterion("accuracy", "書いてあることが正しく、出典と合う"), RUBRIC.criteria[1]),
    )
    assert RUBRIC.version == Rubric("技術書", RUBRIC.criteria).version
    assert reworded.version != RUBRIC.version
    assert evaluator_version(LengthGrader(), reworded) != evaluator_version(LengthGrader(), RUBRIC)


@pytest.mark.parametrize(
    "criteria",
    [(), (Criterion("a", "x"), Criterion("a", "y"))],
)
def test_a_rubric_needs_distinct_criteria(criteria):
    with pytest.raises(ValueError):
        Rubric("技術書", criteria)


def test_results_go_to_opentelemetry_as_evaluation_events():
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    sink = OpenTelemetrySink(provider.get_tracer("test"))
    grade_book_version(Chapters(), LengthGrader(), RUBRIC, sink, "llm-intro", "abc1234")
    spans = {span.name: span for span in exporter.get_finished_spans()}
    assert set(spans) == {"evaluate ch01", "evaluate ch02"}
    events = spans["evaluate ch01"].events
    assert [event.name for event in events] == [EVENT_NAME, EVENT_NAME]
    read_back = EvaluationResult.from_attributes(dict(events[1].attributes or {}))
    assert (read_back.name, read_back.score_value) == ("clarity", 0.4)
