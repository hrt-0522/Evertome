"""章の関門の判定を、評価の記録（約束 3）として出す（#337）。"""

import json

from textbook_creator.application.phases.write import nodes
from textbook_creator.contracts.evaluation import (
    EVENT_NAME,
    EvaluationResult,
    EvaluatorKind,
    ScoreLabel,
)
from textbook_creator.domain.layout import BookPaths

from .test_code_verifier import verifying_book
from .test_write import run_write


def evaluation_records(book) -> list[EvaluationResult]:
    records = []
    for spans in BookPaths(book).runs_dir.glob("*/spans.jsonl"):
        for line in spans.read_text(encoding="utf-8").splitlines():
            span = json.loads(line)
            for event in span["events"]:
                if event["name"] == EVENT_NAME:
                    records.append(EvaluationResult.from_attributes(event["attributes"]))
    return records


async def test_the_gate_records_each_verdict_of_every_round(book, run_plan):
    verifying_book(book)
    await run_plan(book)
    await run_write(book)
    records = [record for record in evaluation_records(book) if record.subject.chapter_id == "ch01"]
    by_round = {
        (record.subject.round, record.name): record
        for record in records
        if record.subject.attempt == 1
    }
    # 作り物の検証役は ch01 の 1 周目で失敗を返す → 関門で落ち、2 周目で通る
    first_verify = by_round[(1, "code_verification")]
    assert (first_verify.score_label, first_verify.score_value) == (ScoreLabel.FAIL, 0.0)
    assert first_verify.explanation
    assert by_round[(1, "chapter_gate")].score_label is ScoreLabel.FAIL
    for name in ("machine_check", "content", "citations", "code_verification", "chapter_gate"):
        second = by_round[(2, name)]
        assert (second.score_label, second.score_value) == (ScoreLabel.PASS, 1.0), name
        assert second.evaluator_kind is EvaluatorKind.GATE
    assert by_round[(2, "content")].evaluator_version == nodes.GATE_VERSIONS["content"]
    assert by_round[(2, "chapter_gate")].subject.book_id == book.name
