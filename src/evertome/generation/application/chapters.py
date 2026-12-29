"""章の一覧と、章 1 つの詳細（#359）。章を本の言葉で探して開くため。

章の進み具合は write/progress.json、周ごとの記録は write/rounds/<章>/<試行>-<周>/ にある。
ここは読むだけで、書き換えない。
"""

import re
from typing import Any, Literal

from evertome.generation.application.revisions import revision_list
from evertome.generation.application.services import BookServices
from evertome.generation.domain.book import ChapterProgress

# 状態の絞り込み。waiting は「これから」のうち素材待ちのもの
ChapterFilter = Literal["passed", "needs_human", "todo", "waiting"]

ROUND_DIR = re.compile(r"^(\d+)-(\d+)$")
REVIEWS = ("content", "citations", "verify")


def chapter_json(services: BookServices, chapter: ChapterProgress) -> dict[str, Any]:
    return {
        "id": chapter.id,
        "title": chapter.title,
        "part_id": chapter.part_id,
        "status": chapter.status,
        "status_label": chapter.status_label,
        "attempts": chapter.attempts,
        "note": chapter.note,
        "note_code": chapter.note_code or None,
        "note_values": chapter.note_values,
        "waiting_for": chapter.waiting_for,
        "page": services.paths.published_page_path(chapter.id).exists(),
    }


def matches(
    chapter: ChapterProgress, status: ChapterFilter | None, min_attempts: int, words: str
) -> bool:
    if status == "waiting":
        if not (chapter.status == "todo" and chapter.waiting_for):
            return False
    elif status is not None and chapter.status != status:
        return False
    if chapter.attempts < min_attempts:
        return False
    if words:
        text = f"{chapter.id} {chapter.title} {chapter.note}".casefold()
        return all(word in text for word in words.casefold().split())
    return True


def chapters_view(
    services: BookServices,
    status: ChapterFilter | None = None,
    min_attempts: int = 0,
    words: str = "",
) -> dict[str, Any]:
    """章の一覧（設計書の並び順）、状態ごとの数（絞り込みによらず本の全部）、並びの位置。"""
    progress = services.progress.progress()
    chapters = progress.chapters if progress else []
    counts = progress.counts() if progress else {"passed": 0, "needs_human": 0, "todo": 0}
    return {
        "items": [
            chapter_json(services, chapter)
            for chapter in chapters
            if matches(chapter, status, min_attempts, words.strip())
        ],
        "counts": {**counts, "waiting": progress.waiting_count() if progress else 0},
        # 設計書の並びの位置（区切って読むときの鍵。絞り込みで位置がずれないよう、本の全部で数える）
        "positions": {chapter.id: index for index, chapter in enumerate(chapters)},
    }


def review_json(data: dict[str, Any] | None) -> dict[str, Any] | None:
    """検査役の判定（内容・出典）かコードの検証の結果。なければ None。"""
    if data is None:
        return None
    errors = data.get("errors") or data.get("problems") or []
    return {
        "passed": bool(data.get("passed")),
        "summary": str(data.get("summary", "")),
        "errors": [
            {
                "location": str(error.get("location", "")),
                "problem": str(error.get("problem", "")),
                "fix": str(error.get("fix", "")),
            }
            for error in errors
            if isinstance(error, dict)
        ],
    }


def rounds_json(services: BookServices, chapter_id: str) -> list[dict[str, Any]]:
    """周ごとの記録（試行と周の順）：執筆役の要約と、検査役・コードの検証の判定。"""
    rounds_dir = services.paths.rounds_dir(chapter_id)
    if not rounds_dir.is_dir():
        return []
    found = []
    for entry in rounds_dir.iterdir():
        matched = ROUND_DIR.match(entry.name)
        if entry.is_dir() and matched:
            found.append((int(matched[1]), int(matched[2])))
    store = services.chapter_rounds
    result = []
    for attempt, round_number in sorted(found):
        writer = store.round_file(chapter_id, attempt, round_number, "writer") or {}
        result.append(
            {
                "attempt": attempt,
                "round": round_number,
                "writer_summary": str(writer.get("summary", "")),
                **{
                    name: review_json(store.round_file(chapter_id, attempt, round_number, name))
                    for name in REVIEWS
                },
            }
        )
    return result


def chapter_detail(services: BookServices, chapter_id: str) -> dict[str, Any] | None:
    """章 1 つ：進み具合、周ごとの判定、この章の修正項目。進み具合にない章は None。"""
    progress = services.progress.progress()
    if progress is None:
        return None
    try:
        chapter = progress.find(chapter_id)
    except KeyError:
        return None
    return {
        "chapter": chapter_json(services, chapter),
        "rounds": rounds_json(services, chapter_id),
        "revisions": revision_list(
            services, [item for item in services.revisions.items() if chapter_id in item.pages]
        ),
    }
