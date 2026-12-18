"""章の再試行で件数を増やさず、表現の不足と個別の指摘を集計する。"""

import unicodedata
from collections import defaultdict
from collections.abc import Iterator
from typing import Any

from evertome.generation.application.services import BookServices
from evertome.generation.domain.design import MaterialFinding, chapter_ids


def findings(book: BookServices) -> Iterator[tuple[str, MaterialFinding]]:
    design = book.plan.latest_design()
    if not design:
        return
    for part in design.get("parts", []):
        for chapter in part["chapters"]:
            for section in chapter["sections"]:
                for point in section.get("points", []):
                    if isinstance(point, dict):
                        for entry in point.get("findings", []):
                            yield chapter["chapter_id"], MaterialFinding.model_validate(entry)
    for chapter_id in chapter_ids(design["outline"]):
        for role in ("writer", "content", "citations"):
            result = book.chapter_rounds.latest_round_file(chapter_id, role) or {}
            for entry in result.get("material_findings", []):
                yield chapter_id, MaterialFinding.model_validate(entry)


def summarize(records: list[tuple[str, str, MaterialFinding]]) -> dict[str, Any]:
    groups: dict[tuple[str, str, str], dict[tuple[str, str], list[dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for book, chapter, finding in records:
        need = " ".join(unicodedata.normalize("NFKC", finding.need).casefold().split())
        examples = groups[finding.category, finding.kind, need][book, chapter]
        if finding.model_dump() not in examples:
            examples.append(finding.model_dump())
    gaps = []
    individual = []
    for (category, kind, need), chapters in sorted(groups.items()):
        targets = [
            dict(book=b, chapter=c, examples=examples)
            for (b, c), examples in sorted(chapters.items())
        ]
        if category != "gap":
            individual.extend(targets)
            continue
        books = len({book for book, _ in chapters})
        templates = sorted({ex["template"] for examples in chapters.values() for ex in examples})
        action = (
            "新しいテンプレートを試作"
            if templates == ["none"]
            else "、".join(templates) + " の拡張を検討"
        )
        gaps.append(
            dict(
                kind=kind,
                need=need,
                books=books,
                targets=targets,
                proposal=f"{need}：{action}。各章の設定で再生成し、目標と代替表現を照合する。",
            )
        )
    gaps.sort(key=lambda gap: (-gap["books"], -len(gap["targets"])))
    return dict(gaps=gaps, individual=individual)
