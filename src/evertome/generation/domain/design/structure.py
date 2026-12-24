"""章の順序・操作要件・付録と素材の整合。"""

import re

from evertome.generation.domain.series import (
    MARKS,
    line_needs,
)

from .outline import APPENDIX_ID, ASSET_ID, CHAPTER_ID, Interaction, Outline
from .wording import figure_first


def check_outline(outline: Outline) -> list[str]:
    problems = []
    chapters = [chapter for part in outline.parts for chapter in part.chapters]
    ids = [c.id for c in chapters]
    problems = _identifiers(outline, ids)
    known = set(ids)
    order = {chapter_id: index for index, chapter_id in enumerate(ids)}
    for chapter in chapters:
        for index, need in enumerate(chapter.interactions):
            where = f"要件未達：{chapter.id} interactions[{index}]"
            problems.extend(_interaction(need, where))
        for dependency in chapter.depends_on:
            if dependency not in known:
                problems.append(f"{chapter.id} が知らない章 {dependency} に依存している")
            elif order[dependency] >= order[chapter.id]:
                problems.append(
                    f"{chapter.id} があとの章 {dependency} に依存している（読む順と逆）"
                )
    return problems + _back_matter(outline, known) + _assets(outline, known)


def _identifiers(outline: Outline, ids: list[str]) -> list[str]:
    problems = []
    duplicated = sorted({i for i in ids if ids.count(i) > 1})
    if duplicated:
        problems.append("章の ID が重なっている：" + "、".join(duplicated))
    bad = [i for i in ids if not CHAPTER_ID.match(i)]
    if bad:
        problems.append("章の ID の形が違う（ch01 の形にする）：" + "、".join(bad))
    part_ids = [part.id for part in outline.parts]
    if len(set(part_ids)) != len(part_ids):
        problems.append("部の ID が重なっている")
    return problems


def _interaction(need: Interaction, where: str) -> list[str]:
    problems = []
    marks = line_needs(need.requirement)
    if marks is not None and (
        need.mode not in ("paper", "series")
        or not marks <= MARKS.keys()
        or not marks.issubset(need.metrics)
    ):
        problems.append(
            f"{where} 数直線は series または paper。比較する位置 {sorted(marks)}"
            " を metrics にそろえる。印にできるのは mean,median,min,max"
        )
    if need.mode != "series" and (
        need.answer_order == "ascending-first"
        or (need.mode != "paper" and (need.unit or need.metrics))
    ):
        problems.append(f"{where} 数列の単位・観測量・自動昇順は series に指定")
    return problems + _layout(need, where)


def _layout(need: Interaction, where: str) -> list[str]:
    problems = []
    if need.figure_position != "before" and figure_first(need.requirement):
        problems.append(f"{where} 図を先に見る指定を figure_position=before に反映")
    if need.layout != "branch" and re.search("図で場合分け|分岐図", need.requirement):
        problems.append(f"{where} 分岐図の指定を layout=branch に反映")
    return problems


def _back_matter(outline: Outline, known: set[str]) -> list[str]:
    problems = []
    for term in outline.glossary:
        if term.first_chapter not in known:
            problems.append(f"用語「{term.term}」を定義する章 {term.first_chapter} がない")
    appendix_ids = [appendix.id for appendix in outline.appendices]
    if len(set(appendix_ids)) != len(appendix_ids):
        problems.append("付録の ID が重なっている")
    bad_appendices = [i for i in appendix_ids if not APPENDIX_ID.match(i)]
    if bad_appendices:
        problems.append("付録の ID の形が違う（appA の形にする）：" + "、".join(bad_appendices))
    return problems


def _assets(outline: Outline, known: set[str]) -> list[str]:
    problems = []
    asset_ids = [asset.id for asset in outline.required_assets]
    if len(set(asset_ids)) != len(asset_ids):
        problems.append("素材の ID が重なっている")
    for asset in outline.required_assets:
        if not ASSET_ID.match(asset.id):
            problems.append(f"素材の ID の形が違う（英小文字・数字・ハイフン）：{asset.id}")
        if not asset.files.strip() or asset.files.startswith("/") or ".." in asset.files:
            problems.append(f"素材 {asset.id} の確かめるファイルの形が使えない：{asset.files!r}")
        if not asset.steps:
            problems.append(f"素材 {asset.id} に、人がやる手順がない")
        unknown = [chapter_id for chapter_id in asset.chapters if chapter_id not in known]
        if unknown or not asset.chapters:
            problems.append(f"素材 {asset.id} を使う章がない・知らない章：" + "、".join(unknown))
    return problems
