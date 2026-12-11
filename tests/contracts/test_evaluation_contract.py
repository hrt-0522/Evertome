"""約束 3（評価の記録）の契約テスト。関門も外からの採点も、この形で出し、観測が読み戻せる。"""

import pytest
from pydantic import ValidationError

from textbook_creator.contracts import evaluation
from textbook_creator.contracts.evaluation import (
    EvaluationResult,
    EvaluationSubject,
    EvaluatorKind,
    ScoreLabel,
    summarize,
)

SUBJECT = EvaluationSubject(book_id="llm-intro", chapter_id="ch03", attempt=1, round=2)


def result(**changes) -> EvaluationResult:
    values = {
        "name": "citations",
        "score_label": ScoreLabel.FAIL,
        "score_value": 0.0,
        "explanation": "出典 3 の日付が本文と合わない",
        "evaluator_kind": EvaluatorKind.GATE,
        "evaluator_version": "a1b2c3d4e5f6",
        "subject": SUBJECT,
        **changes,
    }
    return EvaluationResult(**values)


def test_the_attributes_use_the_opentelemetry_names():
    attributes = result().to_attributes()
    assert attributes == {
        "gen_ai.evaluation.name": "citations",
        "gen_ai.evaluation.score.label": "fail",
        "gen_ai.evaluation.score.value": 0.0,
        "gen_ai.evaluation.explanation": "出典 3 の日付が本文と合わない",
        "textbook.evaluator.kind": "gate",
        "textbook.evaluator.version": "a1b2c3d4e5f6",
        "textbook.book.id": "llm-intro",
        "textbook.chapter.id": "ch03",
        "textbook.attempt": 1,
        "textbook.round": 2,
        "textbook.evaluation.names_version": evaluation.NAMES_VERSION,
    }
    assert evaluation.EVENT_NAME == "gen_ai.evaluation.result"


def test_attributes_read_back_to_the_same_record():
    original = result(
        subject=SUBJECT.model_copy(update={"book_version": "abc1234", "config_version": "c0ffee"}),
        evaluator_kind=EvaluatorKind.EXTERNAL,
        score_label=ScoreLabel.PASS,
        score_value=0.8,
    )
    assert EvaluationResult.from_attributes(original.to_attributes()) == original


def test_a_record_without_a_score_leaves_the_value_out():
    attributes = result(score_label=ScoreLabel.NEEDS_HUMAN, score_value=None).to_attributes()
    assert "gen_ai.evaluation.score.value" not in attributes
    assert EvaluationResult.from_attributes(attributes).score_value is None


@pytest.mark.parametrize(
    "changes",
    [
        {"score_value": 1.5},
        {"score_value": -0.1},
        {"name": ""},
        {"evaluator_version": ""},
        {"score_label": "maybe"},
        {"evaluator_kind": "other"},
        {"explanation": "x" * 1001},
    ],
)
def test_records_outside_the_contract_are_refused(changes):
    with pytest.raises(ValidationError):
        result(**changes)


def test_unknown_fields_are_refused():
    with pytest.raises(ValidationError):
        EvaluationSubject(book_id="a", chapter_id="b", extra="x")  # type: ignore[call-arg]


def test_summarize_keeps_explanations_short():
    assert summarize(" 改行\nと  空白 ") == "改行 と 空白"
    long = summarize("あ" * 2000)
    assert len(long) == evaluation.EXPLANATION_LIMIT and long.endswith("…")
