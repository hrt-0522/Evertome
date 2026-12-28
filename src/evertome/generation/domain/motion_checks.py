"""「動かし方」と選んだ教材の対応。分かりやすさの判断は査読がし、ここは抜けと食い違いだけを見る。"""

from collections.abc import Iterable, Iterator

from evertome.generation.domain.design import (
    CONTROL_RANGES,
    ChapterDetail,
    Explanation,
    PartDetail,
)

MOTION_VERSION = 3  # 説明ごとに動かし方を決める設計（quality_version）
Place = tuple[str, str, int]  # 章、節、項目の番号（1 始まり）


def points(chapter: ChapterDetail) -> Iterator[tuple[Place, Explanation | str]]:
    if (chapter.quality_version or 0) < MOTION_VERSION:
        return
    for section in chapter.sections:
        for index, point in enumerate(section.points, 1):
            yield (chapter.chapter_id, section.id, index), point


def moves(point: Explanation) -> bool:
    return bool({"stage", "animation", "video"} & set(point.kinds)) or adjustable(point)


def adjustable(point: Explanation) -> bool:
    """読者が値を変えて、結果の形や数がその場で変わるか。"""
    mode = point.practice.mode if point.practice else ""
    return (
        bool(point.stage and point.stage.controls)
        or "animation" in point.kinds
        or mode == "series"
        or bool(CONTROL_RANGES.get(mode))
    )


def problem(point: Explanation | str) -> str | None:
    if isinstance(point, str) or not point.motion:
        return "motion がない。読者が頭の中で追う変化を先に書き、動かし方を決める"
    way = point.motion.way
    if way == "none":
        # 数直線などの操作は、予想して確かめる問いとして置くことがあるので飾りとみなさない
        if {"stage", "animation"} & set(point.kinds):
            return (
                "動かさない（none）と決めた説明に動く教材がある。飾りなら外し、要るなら way を直す"
            )
        return None
    if any(finding.category == "gap" for finding in point.findings):
        return None  # 今の部品で表せないことを、代替と一緒に記録してある
    if not moves(point):
        return f"{way} で見せると決めたのに動く教材がない。kinds に stage を入れて手順を書く"
    if way == "parameter" and not adjustable(point):
        return "parameter で見せると決めたのに、読者が変えるつまみがない。stage の controls を足す"
    return None


def motion_issues(detail: PartDetail) -> list[tuple[Place, str]]:
    return [
        (place, reason)
        for chapter in detail.chapters
        for place, point in points(chapter)
        if (reason := problem(point))
    ]


def still_points(details: Iterable[PartDetail]) -> dict[Place, str]:
    """動く教材のない説明と、その部。計画レビューが 1 件ずつ判定する。"""
    return {
        place: detail.part_id
        for detail in details
        for chapter in detail.chapters
        for place, point in points(chapter)
        if isinstance(point, str) or not moves(point)
    }
