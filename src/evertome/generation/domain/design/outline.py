"""全体構成と章・部・付録・素材の指定。"""

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from evertome.generation.domain.layout import COVER_ID
from evertome.generation.domain.series import (
    Metric,
)

Position = Literal["before", "after"]
AnswerOrder = Literal["result-first", "reason-first", "ascending-first"]


class Interaction(BaseModel, extra="forbid"):
    figure_position: Position | None = None
    layout: Literal["flow", "branch"] | None = None
    answer_order: AnswerOrder | None = None
    unit: str | None = Field(default=None, min_length=1, description="数列の入力単位")
    requirement: str = Field(min_length=1, description="要件書の読者操作の原文")
    mode: str = Field(min_length=1, description="必要な操作。実現不能なら unsupported")
    metrics: list[Metric] = Field(default_factory=list, description="数列で必須の観測量")


class ChapterPlan(BaseModel):
    interactions: list[Interaction] = Field(default_factory=list)
    id: str = Field(description="章の ID。ch01 のように 2 桁の番号")
    title: str
    scope: str = Field(description="この章で扱うこと（2〜3 文）")
    out_of_scope: str = Field(default="", description="この章では扱わず、ほかの章に任せること")
    depends_on: list[str] = Field(default_factory=list, description="先に読む必要がある章の ID")
    key_sources: list[str] = Field(
        default_factory=list, description="根拠にする一次資料（URL か名前）"
    )


class PartPlan(BaseModel):
    id: str = Field(description="部の ID。p1 のように")
    title: str
    goal: str = Field(description="この部を読み終えるとできること")
    chapters: list[ChapterPlan]


class Term(BaseModel):
    term: str
    definition: str
    first_chapter: str = Field(description="最初に定義する章の ID")


class RequiredAsset(BaseModel):
    """執筆が自分では用意できず、人が入手して assets/<id>/ に置く素材（公式のアイコンなど）。"""

    id: str = Field(description="置くフォルダの名前（assets/<id>/）。英小文字・数字・ハイフン")
    title: str = Field(description="何の素材か（例：AWS 公式アーキテクチャアイコン）")
    purpose: str = Field(description="本の中で何に使うか")
    source: str = Field(description="入手先（公式の配布ページの URL）")
    steps: list[str] = Field(
        description="人がやる手順（どこから何を取ってきて、どう展開し、どのファイルを置くか）"
    )
    files: str = Field(
        description="置いたかを確かめるファイルの形（assets/<id>/ からの glob。例：**/*.svg）"
    )
    chapters: list[str] = Field(description="この素材を使う章の ID")


class AppendixPlan(BaseModel):
    """付録（章の後ろに置く、本文の章ではないページ）。原稿は manuscript/<id>/draft.html。"""

    id: str = Field(description="付録の ID。appA のように app と英大文字 1 字")
    title: str
    scope: str = Field(default="", description="この付録に載せること")


class Outline(BaseModel):
    title: str
    summary: str = Field(description="本全体の流れ（3〜5 文）")
    parts: list[PartPlan]
    glossary: list[Term] = Field(default_factory=list, description="本の中で表記を揃える用語")
    conventions: list[str] = Field(
        default_factory=list, description="本全体の決まり（表記、コードの書き方など）"
    )
    assumptions: list[str] = Field(
        default_factory=list, description="要件書で決めきれず、仮定したこと"
    )
    required_assets: list[RequiredAsset] = Field(
        default_factory=list,
        description="人が入手して置く素材（執筆が自分で用意できないもの）。なければ空",
    )
    appendices: list[AppendixPlan] = Field(
        default_factory=list, description="付録（開発環境の準備、コードの一覧など）。なければ空"
    )


CHAPTER_ID = re.compile(r"^ch\d{2}$")


ASSET_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")


APPENDIX_ID = re.compile(r"^app[A-Z]$")


def chapter_numbers(outline: dict[str, Any]) -> dict[str, int]:
    """章 ID → 表示する番号（部をまたいだ通し番号、1 から）。

    番号は ID（ch05）ではなく設計書の並び順で決める（#60）。新しい章を差し込むとき、
    ID とファイルはそのままにして、空いている ID（ch23 など）を付けられるようにするため。
    """
    return {chapter_id: index for index, chapter_id in enumerate(chapter_ids(outline), start=1)}


def chapter_ids(outline: dict[str, Any]) -> list[str]:
    """設計書の構成（outline）に並ぶ章の ID（部をまたいだ並び順）。"""
    return [
        chapter["id"] for part in outline.get("parts", []) for chapter in part.get("chapters", [])
    ]


def parts_needing_detail(
    previous: Outline | None, revised: Outline, flagged: set[str]
) -> list[str]:
    """構成を直したあと、細分化をやり直す部の ID（構成の並び順）。

    細分化は、部の中身（題・ねらい・章）、章の通し番号（節の ID の頭になる）、
    本全体の決まり（用語・表記）に従って作る。どれも変わっていない部はやり直さない（#130）。
    指摘のあった部（flagged）は、変わっていなくてもやり直す。
    """
    if previous is None or (previous.glossary, previous.conventions) != (
        revised.glossary,
        revised.conventions,
    ):
        return [part.id for part in revised.parts]
    previous_parts = {part.id: part for part in previous.parts}
    previous_numbers = chapter_numbers(previous.model_dump())
    revised_numbers = chapter_numbers(revised.model_dump())
    redo = []
    for part in revised.parts:
        numbers_moved = any(
            previous_numbers.get(chapter.id) != revised_numbers[chapter.id]
            for chapter in part.chapters
        )
        if part.id in flagged or part != previous_parts.get(part.id) or numbers_moved:
            redo.append(part.id)
    return redo


def page_number(outline: dict[str, Any], page_id: str) -> int:
    """見出し・図のキャプションに使う番号。章は設計書の並び順、表紙の本文は 0（#80）。"""
    return 0 if page_id == COVER_ID else chapter_numbers(outline)[page_id]


# 表紙の本文の 0.3 に置く目次の印。プログラムが部と章の目次に差し替える（#80）
