"""動く図の重なりを、本文を書く前の計画の検査で見つける。"""

from stage_examples import EXAMPLES
from tools import needs_tools

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.fake.rendering import SimulatedRenderer
from evertome.generation.adapters.rendering.browser import BrowserRenderer
from evertome.generation.application.app import respond
from evertome.generation.application.site.stage_trial import trial_errors
from evertome.generation.domain.design import PartDetail

CROWDED = dict(
    title="長い名前",
    description="つながりを見てください。",
    source="""
names = {i: "とても長い名前の頂点" + str(i) for i in range(6)}
place = {i: [i * 0.1, 0] for i in range(6)}
step("はじめ", network("図", names, [], place=place))
step("おわり", network("図", names, [[0, 1]], place=place))
""",
)
BROKEN = {**EXAMPLES["parabola"], "source": "step(1)"}


def explained(stage):
    return dict(
        topic="動き",
        goal="動きを追える",
        kinds=["stage"],
        reason="途中を追うため",
        fallback="手順を文章で読む",
        stage=stage,
    )


def planned(*specs) -> PartDetail:
    section = dict(id="1.1", title="動き", points=[explained(s) for s in specs])
    return PartDetail.model_validate(
        dict(
            part_id="p1", chapters=[dict(chapter_id="ch01", sections=[section], acceptance=["図"])]
        )
    )


@needs_tools("chromium")
def test_crowded_picture_is_found_before_writing():
    detail = planned(EXAMPLES["binary_search"], CROWDED, BROKEN)
    found = trial_errors(detail, BrowserRenderer())
    assert found and {(chapter, section, index) for chapter, section, index, _ in found} == {
        ("ch01", "1.1", 2)
    }
    assert all("重なる文字" in problem or "端で切れる" in problem for *_, problem in found)
    assert trial_errors(detail, BrowserRenderer(), chapters=["ch02"]) == []


def test_missing_browser_does_not_stop_the_plan():
    class Unavailable(SimulatedRenderer):
        def probe_stages(self, paths, chapter, cases, pictures):
            return ["【組立】動く図の検査を Chromium で完了できませんでした"]

    assert trial_errors(planned(EXAMPLES["binary_search"]), Unavailable()) == []


async def test_planner_is_asked_to_fix_the_crowded_picture(book, run_plan, monkeypatch):
    write_json_atomic(open_book(book).paths.meta_path, {"name": "図", "simulate": True})
    asked = []
    trials = []

    def once(self, paths, chapter, cases, pictures):
        trials.append(chapter)
        text = f"【設計】動く図の重なる文字「あ」「い」。文字か数を減らす（{cases[0]['id']}）"
        return [text] if len(trials) == 1 else []

    monkeypatch.setattr(SimulatedRenderer, "probe_stages", once)

    def agent(options, prompt, services):
        data = respond(options, prompt, services)
        title = options.output_format["schema"]["title"]
        if title == "PartDetail" and data["part_id"] == "p1":
            asked.append(prompt)
            data["chapters"][0]["sections"][0]["points"] = [explained(EXAMPLES["linked_list"])]
        if title == "PlanReview":
            data["errors"] = []
        return data

    await run_plan(book, agent)
    assert any("重なる文字「あ」「い」" in prompt for prompt in asked[1:])
    assert not [e for e in open_book(book).plan.latest_design()["unresolved"] if "重なる" in str(e)]
