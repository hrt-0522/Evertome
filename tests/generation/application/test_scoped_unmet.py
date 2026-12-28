"""約束した操作の割り当てと、残った未達で止める範囲。"""

import dataclasses

import pytest
from book_fixtures import REQUIREMENTS
from stage_examples import BINARY_SEARCH

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import book_app, make_runner, open_book
from evertome.generation.application.app import (
    PLAN_GRAPH,
    WRITE_GRAPH,
    following,
    next_graph,
    respond,
)
from evertome.generation.application.phases.plan import prompts, simulated
from evertome.generation.application.site import quality
from evertome.generation.domain.design import (
    ChapterDetail,
    Interaction,
    Outline,
    check_outline,
    fulfilled,
)


def chapter(points=(), listings=()):
    return ChapterDetail.model_validate(
        dict(
            chapter_id="ch01",
            sections=[dict(id="1.1", title="探す", points=list(points))],
            listings=list(listings),
            acceptance=["動かせる"],
        )
    )


def need(mode):
    return Interaction(requirement="1 手ずつ動きを追える図", mode=mode)


def test_a_moving_picture_fulfils_the_promise():
    point = dict(
        topic="二分探索",
        goal="範囲の減り方が分かる",
        kinds=["stage"],
        reason="範囲を追う",
        fallback="手順を書きます。",
        stage=BINARY_SEARCH,
    )
    assert fulfilled(chapter([point]), need("stage"))
    assert not fulfilled(chapter([dict(point, kinds=[], stage=None)]), need("stage"))
    assert not fulfilled(chapter([point]), need("code"))


def test_an_example_the_reader_can_run_fulfils_the_promise():
    example = dict(file="search.py", stdout="3\n")
    assert fulfilled(chapter(listings=[example]), need("code"))
    shown = dict(example, fallback="この環境では動かせません")
    assert not fulfilled(chapter(listings=[shown]), need("code"))
    assert not fulfilled(chapter(listings=[example]), need("stage"))


def test_planner_knows_the_operations_and_unknown_ones_return_to_it():
    text = prompts.outline_prompt({}, None, [], 1)
    assert "なら stage" in text and "なら code" in text
    data = simulated.outline("")
    data["parts"][0]["chapters"][0]["interactions"] = [need("magic").model_dump()]
    assert any("知らない操作" in p for p in check_outline(Outline.model_validate(data)))


@pytest.fixture
def unmet_book(book, run_plan):
    """ch01 の約束だけが実現できない計画。"""
    calls = []

    def plan(options, prompt, services):
        data = simulated.respond(options, prompt, services)
        schema = options.output_format["schema"]["title"]
        calls.append((schema, prompt))
        if schema == "Outline":
            data["parts"][0]["chapters"][0]["interactions"] = [
                dict(requirement="音声で答える", mode="unsupported")
            ]
        if schema == "PlanReview":
            data["errors"] = []
        return data

    async def run():
        open_book(book).intake.commit(REQUIREMENTS)
        assert (await run_plan(book, plan)).outcome == "planned"
        return open_book(book), calls

    return run


async def test_unreachable_promise_is_asked_once_and_then_reviewed(unmet_book):
    services, calls = await unmet_book()
    names = [name for name, _ in calls]
    assert names.count("Outline") == 2 and names[-1] == "PlanReview"
    assert "音声で答える" in calls[-1][1].split("## 記録済みの未達")[1]
    unresolved = services.plan.latest_design()["unresolved"]
    assert [(e["target"], e["location"]) for e in unresolved] == [("outline", "ch01")]
    assert "音声で答える" in unresolved[0]["problem"]


async def test_only_the_chapter_with_the_promise_waits(unmet_book, book):
    services, _ = await unmet_book()
    design = services.plan.latest_design()
    assert quality.gaps(design) and quality.gaps(design, "ch01")
    assert not quality.gaps(design, "ch02") and not quality.gaps(design, "ch03")

    app = dataclasses.replace(book_app(book, WRITE_GRAPH), simulation_responder=respond)
    runner = make_runner(app, simulate=True, simulate_step=0)
    assert (await runner.start(WRITE_GRAPH, {})).outcome == "set_aside"
    chapters = {c.id: c.status for c in services.progress.progress().chapters}
    assert chapters.pop("ch01") == "needs_human"
    assert set(chapters.values()) == {"passed"}


def test_gaps_reach_the_chapters_they_name():
    part = dict(
        part_id="p1", chapters=[dict(chapter_id=c, quality_version=3) for c in ("ch01", "ch02")]
    )
    other = dict(part_id="p2", chapters=[dict(chapter_id="ch03", quality_version=3)])

    def held(target, location):
        issue = dict(target=target, location=location, problem="要件未達：約束")
        design = dict(parts=[part, other], unresolved=[issue])
        return [c for c in ("ch01", "ch02", "ch03") if quality.gaps(design, c)]

    assert held("p1", "ch02 2.1 #1") == ["ch02"]
    assert held("p1", "節の説明") == ["ch01", "ch02"]
    assert held("outline", "全体") == ["ch01", "ch02", "ch03"]


async def test_a_book_without_a_written_chapter_goes_back_to_the_plan(unmet_book, book):
    services, _ = await unmet_book()
    design = services.plan.latest_design()
    path = services.paths.design_dir / "v001.json"
    design["unresolved"][0]["location"] = "全体"
    write_json_atomic(path, design)
    app = dataclasses.replace(book_app(book, WRITE_GRAPH), simulation_responder=respond)
    runner = make_runner(app, simulate=True, simulate_step=0)
    assert (await runner.start(WRITE_GRAPH, {})).outcome == "set_aside"
    assert following(services, WRITE_GRAPH, "completed") is None
    assert next_graph(services) == PLAN_GRAPH
