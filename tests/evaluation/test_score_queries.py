"""評価の基盤が、採点の記録を DuckDB でその場で読む（#506。ADR 0092）。

点の推移と、物差しの項目どうしの比較。
"""

import pytest

from evertome.contracts.evaluation import (
    EvaluationResult,
    EvaluationSubject,
    EvaluatorKind,
    ScoreLabel,
)
from evertome.evaluation.adapters.duckdb_queries import ScoreQueries
from evertome.evaluation.adapters.run_store import JsonlRunStore
from evertome.evaluation.domain.runs import EvaluationRun, ScorePoint, score_trend


def result(name: str, chapter: str, label: ScoreLabel, value: float | None) -> EvaluationResult:
    return EvaluationResult(
        name=name,
        score_label=label,
        score_value=value,
        evaluator_kind=EvaluatorKind.EXTERNAL,
        evaluator_version="machine-1",
        subject=EvaluationSubject(book_id="hon", chapter_id=chapter, book_version="v1"),
    )


def run(run_id: str, finished_at: str, version: str, results) -> EvaluationRun:
    return EvaluationRun(
        id=run_id,
        book_id="hon",
        target="production",
        release_id="r" * 64,
        book_version=version,
        rubric="機械",
        evaluator_version="machine-1",
        started_at=finished_at,
        finished_at=finished_at,
        results=tuple(results),
    )


def seed(tmp_path) -> JsonlRunStore:
    store = JsonlRunStore(tmp_path)
    store.append(
        run(
            "1",
            "2026-12-10T00:00:00+00:00",
            "v1",
            [
                result("density", "ch01", ScoreLabel.PASS, 1.0),
                result("density", "ch02", ScoreLabel.FAIL, 0.4),
                result("headings", "ch01", ScoreLabel.PASS, 1.0),
                result("headings", "ch02", ScoreLabel.NEEDS_HUMAN, None),
            ],
        )
    )
    store.append(
        run(
            "2",
            "2026-12-12T00:00:00+00:00",
            "v2",
            [
                result("density", "ch01", ScoreLabel.PASS, 1.0),
                result("density", "ch02", ScoreLabel.PASS, 0.9),
            ],
        )
    )
    store.append(run("9", "2026-12-11T00:00:00+00:00", "x", []))  # 点のない回は出ない
    return store


def test_trend_matches_the_python_reading(tmp_path):
    store = seed(tmp_path)
    expected = score_trend(store.runs("hon"))
    points = ScoreQueries(tmp_path).score_trend("hon")
    assert points == pytest.approx(expected)
    assert [(point.run_id, point.name) for point in points] == [
        ("1", "density"),
        ("1", "headings"),
        ("2", "density"),
    ]
    first = points[0]
    assert first == ScorePoint(
        run_id="1",
        rubric="機械",
        name="density",
        finished_at="2026-12-10T00:00:00+00:00",
        book_version="v1",
        chapters=2,
        scored=2,
        passed=1,
        mean_score=pytest.approx(0.7),
    )
    assert points[1].scored == 1 and points[1].mean_score == 1.0


def test_no_records_gives_no_points(tmp_path):
    assert ScoreQueries(tmp_path).score_trend("hon") == []


@pytest.mark.parametrize("book_id", ["", "../x", "a/b", ".hidden"])
def test_a_book_id_cannot_leave_the_records(tmp_path, book_id):
    with pytest.raises(ValueError):
        ScoreQueries(tmp_path).score_trend(book_id)
