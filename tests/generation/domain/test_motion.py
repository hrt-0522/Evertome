"""説明ごとに決めた「動かし方」と、選んだ教材が合っていること。"""

import pytest
from stage_examples import EXAMPLES

from evertome.generation.application.phases.plan import simulated
from evertome.generation.domain.design import PartDetail
from evertome.generation.domain.motion_checks import motion_issues, still_points


def part(point, version=3):
    section = dict(id="1.1", title="並べ替え", points=[point])
    chapter = dict(
        chapter_id="ch01", sections=[section], acceptance=["手順"], quality_version=version
    )
    return PartDetail.model_validate(dict(part_id="p1", chapters=[chapter]))


def motion(way):
    return dict(change="値の入れ替え", way=way, reason="一手ごとに並びが変わる")


def moving(name="insertion_sort", **changes):
    return dict(simulated.paper("並べ替え"), kinds=["stage"], stage=EXAMPLES[name], **changes)


def problems(point, version=3):
    return [reason for *_, reason in motion_issues(part(point, version))]


def test_every_new_explanation_says_what_the_reader_follows():
    point = {k: v for k, v in simulated.paper("並べ替え").items() if k != "motion"}
    assert "motion" in problems(point)[0]
    assert problems(point, version=2) == []  # 確定済みの設計はそのまま読める
    assert "motion" in problems("文字だけの項目")[0]


@pytest.mark.parametrize("way", ["steps", "parameter"])
def test_motion_needs_a_material_that_moves(way):
    still = dict(simulated.paper("並べ替え"), motion=motion(way))
    assert "stage" in problems(still)[0]
    assert problems(moving(motion=motion(way))) == []


def test_parameter_needs_something_the_reader_can_change():
    assert "つまみ" in problems(moving("search_tree", motion=motion("parameter")))[0]
    assert problems(moving("search_tree", motion=motion("steps"))) == []


def test_decoration_is_an_error():
    assert "動かさない" in problems(moving(motion=motion("none")))[0]


def test_recorded_gap_is_allowed():
    point = dict(simulated.paper("並べ替え"), motion=motion("steps"))
    point["findings"] = [
        dict(
            topic=point["topic"],
            goal=point["goal"],
            kind="stage",
            category="gap",
            need="音の高さ",
            template="stage-v1",
            attempted="音は出せない",
            fallback="波形で比べる",
        )
    ]
    assert problems(point) == []


def test_reviewer_judges_the_explanations_that_do_not_move():
    assert still_points([part(simulated.paper("並べ替え"))]) == {("ch01", "1.1", 1): "p1"}
    assert still_points([part(moving(motion=motion("steps")))]) == {}
    assert still_points([part(simulated.paper("並べ替え"), 2)]) == {}
