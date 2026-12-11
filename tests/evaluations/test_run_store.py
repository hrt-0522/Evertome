"""採点の記録の置き場（#346）。"""

import pytest

from textbook_creator.contracts.evaluation import (
    EvaluationResult,
    EvaluationSubject,
    EvaluatorKind,
    ScoreLabel,
)
from textbook_creator.evaluations.adapters.run_store import JsonlRunStore
from textbook_creator.evaluations.domain.runs import EvaluationRun, RunStore, latest_by_rubric


def run(run_id: str, rubric: str, book_id: str = "hon") -> EvaluationRun:
    result = EvaluationResult(
        name="accuracy",
        score_label=ScoreLabel.PASS,
        score_value=0.9,
        explanation="根拠",
        evaluator_kind=EvaluatorKind.EXTERNAL,
        evaluator_version="llm-abc",
        subject=EvaluationSubject(book_id=book_id, chapter_id="ch01", book_version="a" * 40),
    )
    return EvaluationRun(
        id=run_id,
        book_id=book_id,
        target="production",
        release_id="r" * 64,
        book_version="a" * 40,
        rubric=rubric,
        evaluator_version="llm-abc",
        started_at="2026-12-11T00:00:00+00:00",
        finished_at="2026-12-11T00:01:00+00:00",
        results=(result,),
    )


def test_runs_are_appended_and_read_back(tmp_path):
    store = JsonlRunStore(tmp_path)
    assert isinstance(store, RunStore)
    assert store.runs("hon") == []
    store.append(run("1", "機械"))
    store.append(run("2", "LLM"))
    store.append(run("3", "機械"))
    store.append(run("9", "機械", book_id="other"))
    runs = store.runs("hon")
    assert [item.id for item in runs] == ["1", "2", "3"]
    assert runs[1] == run("2", "LLM")
    assert [item.id for item in latest_by_rubric(runs)] == ["2", "3"]


@pytest.mark.parametrize("book_id", ["", "../x", "a/b", ".hidden"])
def test_a_book_id_cannot_leave_the_store(tmp_path, book_id):
    with pytest.raises(ValueError):
        JsonlRunStore(tmp_path).runs(book_id)
