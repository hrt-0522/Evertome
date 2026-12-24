"""章・節の詳細と掲載コード。"""

import re

from pydantic import BaseModel, Field

from .materials import Explanation, Text
from .outline import Outline, chapter_numbers


class SectionPlan(BaseModel):
    id: str = Field(description="節の ID。1.2 のように")
    title: str
    points: list[str | Explanation] = Field(description="この節で書くこと（箇条）")


class Artifact(BaseModel):
    id: str = Field(description="図なら fig-01-1、コードなら code-01-1 のように")
    title: str
    purpose: str = Field(description="何を分からせるための図・コードか")


class Listing(BaseModel, extra="forbid"):
    file: str = Field(pattern=r"^[a-zA-Z0-9_][a-zA-Z0-9_-]{0,85}\.[a-z0-9]{1,10}$")
    stdout: str = Field(max_length=32768)
    figures: list[Text] = Field(default_factory=list, max_length=8)
    mock: str = Field(default="", max_length=2048)
    fallback: str = Field(default="", max_length=500)

    def problems(self) -> list[str]:
        suffix = self.file.split(".")[-1]
        if self.fallback:
            if not self.stdout.strip() or self.figures or self.mock:
                return ["表示のみの例には検証済みの出力と理由を残す"]
            return []
        if suffix not in {"py", "sql", "js"}:
            return ["未対応の言語。検証済みの出力と fallback を指定する"]
        if self.mock and suffix == "sql":
            return ["固定モックは Python か JavaScript のみ"]
        if not self.stdout.strip() and not self.figures:
            return ["実行で確かめる出力または PNG がない"]
        if len(set(self.figures)) != len(self.figures) or any(
            not re.fullmatch(r"[\w-]+[.]png", f) for f in self.figures
        ):
            return ["図は重複しない PNG 名を指定する"]
        return []


class ChapterDetail(BaseModel):
    quality_version: int | None = None
    unmet: list[Text] = Field(default_factory=list)
    listings: list[Listing] | None = None
    chapter_id: str
    sections: list[SectionPlan]
    figures: list[Artifact] = Field(default_factory=list)
    code: list[Artifact] = Field(default_factory=list)
    acceptance: list[str] = Field(
        description="この章の合格の条件（機械か検査役が確かめられる書き方で）"
    )


class PartDetail(BaseModel):
    part_id: str
    chapters: list[ChapterDetail]


def check_part(outline: Outline, detail: PartDetail) -> list[str]:
    part = next((p for p in outline.parts if p.id == detail.part_id), None)
    if part is None:
        return [f"構成にない部 {detail.part_id} の細分化がある"]
    problems = []
    expected = [chapter.id for chapter in part.chapters]
    got = [chapter.chapter_id for chapter in detail.chapters]
    missing = [i for i in expected if i not in got]
    extra = [i for i in got if i not in expected]
    if missing:
        problems.append(f"{part.id} で細分化していない章：" + "、".join(missing))
    if extra:
        problems.append(f"{part.id} の構成にない章：" + "、".join(extra))
    numbers = chapter_numbers(outline.model_dump())
    for chapter in detail.chapters:
        if not chapter.sections:
            problems.append(f"{chapter.chapter_id} に節がない")
        number = numbers.get(chapter.chapter_id)
        wrong = [
            section.id
            for section in chapter.sections
            if number is not None and not section.id.startswith(f"{number}.")
        ]
        if wrong:
            problems.append(
                f"{chapter.chapter_id} は第 {number} 章なので、節の ID は「{number}.」で始める："
                + "、".join(wrong)
            )
        if not chapter.acceptance:
            problems.append(f"{chapter.chapter_id} に合格の条件がない")
    return problems
