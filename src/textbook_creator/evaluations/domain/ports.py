"""評価の基盤が外と話す口（docs/design/evaluation.md）。

- 採点するものを読む口（約束 4 の読む側）：本のバージョンを指定して章を読む
- 採点役：物差しの項目 1 つについて、章に点を付ける（機械・LLM・人）
- 結果を出す口：約束 3 の評価の記録を観測に出す
"""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from textbook_creator.contracts.evaluation import EvaluationResult, ScoreLabel
from textbook_creator.evaluations.domain.rubric import Criterion


@dataclass(frozen=True)
class ChapterToGrade:
    """採点する章 1 つ。どの本の、どのバージョンの、どの章か。"""

    book_id: str
    book_version: str
    chapter_id: str
    title: str
    html: str  # 章の原稿（HTML の断片。約束 4 の ChapterText.html）


@dataclass(frozen=True)
class Grade:
    """採点役が返す、項目 1 つの点。"""

    label: ScoreLabel
    value: float | None
    explanation: str = ""


@runtime_checkable
class ChapterReader(Protocol):
    def chapter_ids(self, book_id: str, book_version: str) -> list[str]: ...

    def read_chapter(self, book_id: str, book_version: str, chapter_id: str) -> ChapterToGrade:
        """なければ LookupError。"""
        ...


@runtime_checkable
class Grader(Protocol):
    @property
    def version(self) -> str:
        """採点役のバージョン（指示の文面など、点を左右するものの指紋）。"""
        ...

    def grade(self, chapter: ChapterToGrade, criterion: Criterion) -> Grade: ...


@runtime_checkable
class ResultSink(Protocol):
    def emit(self, results: list[EvaluationResult]) -> None: ...
