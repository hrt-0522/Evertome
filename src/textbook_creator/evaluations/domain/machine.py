"""機械の採点役と、最初の物差し（#343。docs/design/evaluation.md の移り方 3）。

関門（章を通すかの合否）とは別に、「道具が良くなったか」を本ごと・バージョンごとに比べるための数字を
出す。本文（約束 4 の章の原稿）だけから決まった手順で測れる項目から始める。

- 基準の数字は物差しの文面に書く。数字を変えれば物差しのバージョンが変わり、前の点とは比べない
- 採点役のバージョンは、このモジュールのコードの指紋。測り方を変えれば変わる
- 同じ章（同じ本のバージョン）なら、いつ測っても同じ点になる
- 点（約束 3 の 0〜1）は「基準にどれだけ届いたか」。基準に届けば 1 で合格。
  測った数そのものは説明に書く
"""

import hashlib
import inspect
import re
import sys
from collections.abc import Callable

from textbook_creator.contracts.evaluation import ScoreLabel
from textbook_creator.evaluations.domain.ports import ChapterToGrade, Grade
from textbook_creator.evaluations.domain.rubric import Criterion, Rubric

# 本文の出典の印（{{キー}}。application/site/pages.py の CITATION と同じ書き方。評価は生成を
# import しないので写す。同じことはテストが確かめる）
CITATION = re.compile(r"\{\{([A-Za-z0-9][A-Za-z0-9_.-]*)\}\}")
SECTION_HEADING = re.compile(r"<h2\b", re.IGNORECASE)
# 文の長さを測らない部分（コード・数式・図の中の文字）
NOT_PROSE = re.compile(r"<(pre|code|script|style|svg|math)\b.*?</\1>", re.IGNORECASE | re.DOTALL)
TAG = re.compile(r"<[^>]+>")
SENTENCE_END = re.compile(r"[。！？!?]")

CITATIONS_PER_THOUSAND = 1.0
MINIMUM_SECTIONS = 2
LONGEST_AVERAGE_SENTENCE = 60

MACHINE_RUBRIC = Rubric(
    name="本文の機械の物差し",
    criteria=(
        Criterion(
            name="citation_density",
            description=(
                "本文 1,000 字あたりの出典の印（{{キー}}）の数。"
                f"{CITATIONS_PER_THOUSAND} 以上なら合格"
            ),
        ),
        Criterion(
            name="section_structure",
            description=f"節の見出し（h2）の数。{MINIMUM_SECTIONS} 以上なら合格",
        ),
        Criterion(
            name="sentence_length",
            description=(
                "コード・数式・図を除いた本文の、句点で区切った一文の平均の文字数。"
                f"{LONGEST_AVERAGE_SENTENCE} 字以下なら合格（やさしい日本語の目安）"
            ),
        ),
    ),
)


def prose_text(html: str) -> str:
    """コード・数式・図とタグを除いた、読む文の文字（空白はまとめない）。"""
    text = TAG.sub("", NOT_PROSE.sub("", html))
    return re.sub(r"\s+", "", CITATION.sub("", text))


def reached(score: float, explanation: str) -> Grade:
    """基準にどれだけ届いたか（0〜1）から、点と合否を作る。"""
    score = round(min(max(score, 0.0), 1.0), 3)
    label = ScoreLabel.PASS if score >= 1.0 else ScoreLabel.FAIL
    return Grade(label, score, explanation)


def citation_density(chapter: ChapterToGrade) -> Grade:
    characters = len(prose_text(chapter.html))
    if characters == 0:
        return reached(0.0, "本文がない")
    density = round(len(CITATION.findall(chapter.html)) * 1000 / characters, 3)
    explanation = f"本文 {characters} 字に、出典の印が 1,000 字あたり {density}"
    return reached(density / CITATIONS_PER_THOUSAND, explanation)


def section_structure(chapter: ChapterToGrade) -> Grade:
    sections = len(SECTION_HEADING.findall(chapter.html))
    return reached(sections / MINIMUM_SECTIONS, f"節の見出しが {sections}")


def sentence_length(chapter: ChapterToGrade) -> Grade:
    sentences = [part for part in SENTENCE_END.split(prose_text(chapter.html)) if part]
    if not sentences:
        return reached(0.0, "文がない")
    average = round(sum(len(sentence) for sentence in sentences) / len(sentences), 1)
    explanation = f"{len(sentences)} 文の平均が {average} 字"
    return reached(LONGEST_AVERAGE_SENTENCE / average, explanation)


MEASURES: dict[str, Callable[[ChapterToGrade], Grade]] = {
    "citation_density": citation_density,
    "section_structure": section_structure,
    "sentence_length": sentence_length,
}


def code_fingerprint() -> str:
    source = inspect.getsource(sys.modules[__name__])
    return hashlib.sha256(source.encode("utf-8")).hexdigest()[:12]


class MachineGrader:
    """決まった手順で測る採点役。知らない項目は KeyError（採点の手順が人の確認として残す）。"""

    @property
    def version(self) -> str:
        return f"machine-{code_fingerprint()}"

    def grade(self, chapter: ChapterToGrade, criterion: Criterion) -> Grade:
        return MEASURES[criterion.name](chapter)
