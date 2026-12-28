"""動く図の指示：書いてある例と決まりが、実際の部品と食い違わないこと。"""

import json
import re

from evertome.generation.application import stage_guide
from evertome.generation.application.phases.plan import prompts
from evertome.generation.domain.design import (
    STAGE_PROBLEM,
    Explanation,
    PartDetail,
    point_stage_errors,
    practice_issues,
    use_static_alternatives,
)
from evertome.generation.domain.stage import Stage, stage_errors
from evertome.generation.domain.stage.program import SAFE
from evertome.generation.domain.stage.scene import VIEWS


def test_example_in_the_guide_works():
    example = json.loads(stage_guide.STAGE_GUIDE.split("\n")[-1])
    assert stage_errors(Stage.model_validate(example)) == []


def test_guide_names_only_functions_that_exist():
    for name in VIEWS:
        assert f"- {name}(" in stage_guide.STAGE_GUIDE
    listed = re.search(r"f文字列と、(.+?) shuffled", stage_guide.STAGE_GUIDE)
    assert listed and set(listed[1].split()) <= SAFE.keys()


def test_planner_and_reviewer_are_told():
    assert stage_guide.STAGE_GUIDE in prompts.detail_prompt({}, {}, "p1", None, [])
    assert stage_guide.STAGE_REVIEW in prompts.review_prompt({}, {}, [], [], 1)


def point(source, **extra):
    return Explanation.model_validate(
        dict(
            topic="列",
            goal="順番が分かる",
            reason="一手ずつ変わる",
            fallback="表で比べる",
            kinds=["stage"],
            stage=dict(title="列", description="先頭を見てください。", source=source, **extra),
        )
    )


def part(*points):
    section = dict(id="1.1", title="列", points=[p.model_dump() for p in points])
    chapter = dict(chapter_id="ch01", sections=[section], acceptance=["順番"], quality_version=2)
    return PartDetail.model_validate(dict(part_id="p1", chapters=[chapter]))


def test_broken_program_returns_to_the_planner_with_its_line():
    (issue,) = practice_issues(part(point("a = [1]\nstep('列', row('列', b))")))
    assert issue[-1].startswith(STAGE_PROBLEM + "2 行目")


def test_unfixed_stage_is_dropped_and_recorded_without_stopping_the_book():
    good = "step('始め', row('列', [1]))\nstep('終わり', row('列', []))"
    detail = part(point("step(1)"), point(good))
    assert use_static_alternatives(detail)
    broken, kept = detail.chapters[0].sections[0].points
    assert isinstance(broken, Explanation) and isinstance(kept, Explanation)
    assert broken.stage is None and broken.kinds == []
    assert broken.findings[0].kind == "stage" and "行目" in broken.findings[0].attempted
    assert kept.stage and point_stage_errors(kept) == []


def test_guide_explains_quantities_and_counted_values():
    assert "1 つの値に 1 コマ" in stage_guide.STAGE_GUIDE
    assert "数えた変数" in stage_guide.STAGE_GUIDE and "直に書いた数" in stage_guide.STAGE_REVIEW
