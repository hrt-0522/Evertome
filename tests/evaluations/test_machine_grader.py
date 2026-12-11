"""機械の採点役と最初の物差し（#343）。"""

import pytest

from textbook_creator.application.site.pages import CITATION as PAGE_CITATION
from textbook_creator.contracts.evaluation import ScoreLabel
from textbook_creator.evaluations.application.grading import grade_chapter
from textbook_creator.evaluations.domain.machine import (
    CITATION,
    MACHINE_RUBRIC,
    MachineGrader,
    prose_text,
)
from textbook_creator.evaluations.domain.ports import ChapterToGrade, Grader
from textbook_creator.evaluations.domain.rubric import Criterion

GOOD = (
    "<h2>1.1 はじめに</h2><p>エージェントは道具を使って仕事を進める。{{anthropic-agents}}</p>"
    "<h2>1.2 ループ</h2><p>結果を見て次の手を決める。{{react}}</p>"
    "<pre><code>while True:\n    act()  # 長いコードの行は文の長さに入れない。。。</code></pre>"
)


def chapter(html: str) -> ChapterToGrade:
    return ChapterToGrade("hon", "a" * 40, "ch01", "はじめに", html)


def scores(html: str) -> dict[str, tuple[ScoreLabel, float | None]]:
    results = grade_chapter(chapter(html), MachineGrader(), MACHINE_RUBRIC)
    return {result.name: (result.score_label, result.score_value) for result in results}


def test_a_well_formed_chapter_passes_every_criterion():
    assert scores(GOOD) == {
        "citation_density": (ScoreLabel.PASS, 1.0),
        "section_structure": (ScoreLabel.PASS, 1.0),
        "sentence_length": (ScoreLabel.PASS, 1.0),
    }


def test_scores_say_how_far_the_chapter_reached_the_criterion():
    long_sentence = "あ" * 120 + "。"
    graded = scores(f"<h2>一</h2><p>{long_sentence * 10}</p>")
    assert graded["section_structure"] == (ScoreLabel.FAIL, 0.5)
    assert graded["sentence_length"] == (ScoreLabel.FAIL, 0.5)  # 60 字 / 平均 120 字
    assert graded["citation_density"] == (ScoreLabel.FAIL, 0.0)
    assert scores("") == {
        "citation_density": (ScoreLabel.FAIL, 0.0),
        "section_structure": (ScoreLabel.FAIL, 0.0),
        "sentence_length": (ScoreLabel.FAIL, 0.0),
    }


def test_code_and_markup_are_not_prose():
    assert prose_text(GOOD) == (
        "1.1はじめにエージェントは道具を使って仕事を進める。1.2ループ結果を見て次の手を決める。"
    )


def test_the_same_chapter_always_gets_the_same_scores():
    first = grade_chapter(chapter(GOOD), MachineGrader(), MACHINE_RUBRIC)
    assert grade_chapter(chapter(GOOD), MachineGrader(), MACHINE_RUBRIC) == first


def test_an_unknown_criterion_is_left_for_a_person():
    grader = MachineGrader()
    assert isinstance(grader, Grader)
    with pytest.raises(KeyError):
        grader.grade(chapter(GOOD), Criterion("tone", "やさしい言葉か"))


def test_the_grader_reads_citations_like_the_pages_do():
    assert CITATION.pattern == PAGE_CITATION.pattern


def test_the_rubric_states_its_thresholds():
    descriptions = " ".join(criterion.description for criterion in MACHINE_RUBRIC.criteria)
    assert "1.0 以上" in descriptions and "2 以上" in descriptions and "60 字以下" in descriptions
