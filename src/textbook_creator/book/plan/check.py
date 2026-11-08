"""設計書の機械の検査（決まった手順なので、プログラムで行う）。"""

import re

from textbook_creator.book.plan.design import Outline, PartDetail

CHAPTER_ID = re.compile(r"^ch\d{2}$")


def check_outline(outline: Outline) -> list[str]:
    problems = []
    chapters = [chapter for part in outline.parts for chapter in part.chapters]
    ids = [chapter.id for chapter in chapters]
    duplicated = sorted({i for i in ids if ids.count(i) > 1})
    if duplicated:
        problems.append("章の ID が重なっている：" + "、".join(duplicated))
    bad = [i for i in ids if not CHAPTER_ID.match(i)]
    if bad:
        problems.append("章の ID の形が違う（ch01 の形にする）：" + "、".join(bad))
    part_ids = [part.id for part in outline.parts]
    if len(set(part_ids)) != len(part_ids):
        problems.append("部の ID が重なっている")
    known = set(ids)
    order = {chapter_id: index for index, chapter_id in enumerate(ids)}
    for chapter in chapters:
        for dependency in chapter.depends_on:
            if dependency not in known:
                problems.append(f"{chapter.id} が知らない章 {dependency} に依存している")
            elif order[dependency] >= order[chapter.id]:
                problems.append(
                    f"{chapter.id} があとの章 {dependency} に依存している（読む順と逆）"
                )
    for term in outline.glossary:
        if term.first_chapter not in known:
            problems.append(f"用語「{term.term}」を定義する章 {term.first_chapter} がない")
    return problems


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
    for chapter in detail.chapters:
        if not chapter.sections:
            problems.append(f"{chapter.chapter_id} に節がない")
        if not chapter.acceptance:
            problems.append(f"{chapter.chapter_id} に合格の条件がない")
    return problems
