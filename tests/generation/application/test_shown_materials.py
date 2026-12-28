"""設計から差し込まれる教材を、仕上げと修正の役に見せる（#706）。"""

from evertome.generation.application.phases.finish import prompts as finish
from evertome.generation.application.phases.revise import prompts as revise
from evertome.generation.application.prompts import materials_section
from evertome.generation.domain.revisions import RevisionItem

REQUIREMENTS = {"title": "本"}


def point(topic, **changes):
    return dict(topic=topic, kinds=[], practice=None, editor=None, stage=None, svg=None) | changes


def section(sid, points):
    return dict(id=sid, title="節", points=points)


DESIGN = {
    "outline": {
        "title": "本",
        "summary": "流れ",
        "parts": [
            dict(
                id="p1",
                title="部",
                chapters=[dict(id=f"ch0{n}", title="章", scope="範囲") for n in (1, 2)],
            )
        ],
    },
    "parts": [
        dict(
            part_id="p1",
            chapters=[
                dict(
                    chapter_id="ch01",
                    sections=[
                        section(
                            "1.1",
                            [
                                "文字だけの古い形",
                                point("文章だけ"),
                                point(
                                    "中央の求め方",
                                    kinds=["editor"],
                                    editor=dict(source="lo = 4\nhi = 7", expected="5"),
                                    practice=dict(mode="paper"),
                                ),
                                point("探す", kinds=["stage"], stage=dict(title="二分探索")),
                            ],
                        )
                    ],
                ),
                dict(chapter_id="ch02", sections=[section("2.1", [point("表")])]),
            ],
        )
    ],
}


def test_materials_are_listed_where_they_appear():
    shown = materials_section(DESIGN, ["index", "ch01", "ch02", "appA"])
    assert (
        "- 1.1 の 3 番目の説明「中央の求め方」：計算欄（最初の中身：`lo = 4 / hi = 7`）、問い"
        in shown
    )
    assert "- 1.1 の 4 番目の説明「探す」：動く図「二分探索」" in shown
    assert "文章だけ" not in shown and "2.1" not in shown


def test_every_role_that_reads_drafts_sees_the_materials():
    item = RevisionItem(
        id="R001",
        status="accepted",
        source="finish",
        pages=["ch01"],
        problem="欄がない",
        created_at="",
        updated_at="",
    )
    pages = [dict(id="ch01", title="章")]
    prompts = [
        finish.part_review_prompt(REQUIREMENTS, DESIGN, "部", pages, ""),
        finish.cross_review_prompt(REQUIREMENTS, DESIGN, [], ""),
        finish.finisher_prompt(REQUIREMENTS, DESIGN, [dict(pages=["ch01"])], "", ""),
        revise.judge_prompt(REQUIREMENTS, DESIGN, [item], [], ""),
        revise.fixer_prompt(REQUIREMENTS, DESIGN, item, "", 1, 2, {}, ""),
        revise.content_review_prompt(REQUIREMENTS, DESIGN, item, "", "", None, None),
    ]
    assert all("計算欄（最初の中身：`lo = 4 / hi = 7`）" in prompt for prompt in prompts)
