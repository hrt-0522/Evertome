"""本文を書く前に、設計の動く図だけを仮のページに並べ、読者の画面と同じ部品で動かす。"""

import tempfile
from collections.abc import Collection
from pathlib import Path

from evertome.generation.application.site import lessons, stages
from evertome.generation.domain.design import Explanation, PartDetail, point_stage_errors
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.ports import Renderer

# （章、節、何番目の説明、指摘）
Finding = tuple[str, str, int, str]


def trial_errors(
    detail: PartDetail, renderer: Renderer, chapters: Collection[str] | None = None
) -> list[Finding]:
    """重なりとはみ出し。chapters があれば、その章だけを見る。

    手順の誤りがある図は、ほかの検査が返すので飛ばす。【設計】でない失敗（ブラウザを起動できないなど）は
    計画のせいではないので返さない。章の検査がもう一度見る。
    """
    found: list[Finding] = []
    for chapter in detail.chapters:
        if chapters is not None and chapter.chapter_id not in chapters:
            continue
        places: dict[str, tuple[str, int]] = {}
        cases, blocks = [], []
        for section in chapter.sections:
            for index, point in enumerate(section.points, 1):
                if (
                    not isinstance(point, Explanation)
                    or not point.stage
                    or point_stage_errors(point)
                ):
                    continue
                anchor = stages.anchor_of(section.id, index)
                places[anchor] = (section.id, index)
                questions = stages.asked(point.practice.trials if point.practice else [])
                cases.append(dict(id=anchor, **stages.payload(point.stage, questions)))
                blocks.append(stages.block(point.stage, anchor, questions))
        if not cases:
            continue
        with tempfile.TemporaryDirectory(prefix="evertome-stage-") as folder:
            paths = BookPaths(Path(folder))
            head = lessons.asset(paths, "stage.css") + lessons.asset(paths, "stage.js")
            page = paths.page_path(chapter.chapter_id)
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(
                f'<!doctype html><html lang="ja"><meta charset="utf-8">{head}'
                f"<body>{''.join(blocks)}</body></html>",
                encoding="utf-8",
            )
            problems = renderer.probe_stages(paths, chapter.chapter_id, cases, None)
        for problem in problems:
            for anchor, (section_id, index) in places.items():
                if problem.startswith("【設計】") and problem.endswith(f"（{anchor}）"):
                    found.append((chapter.chapter_id, section_id, index, problem))
    return found
