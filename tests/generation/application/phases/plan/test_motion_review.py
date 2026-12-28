"""計画レビューが「動かさずに分かるか」を 1 件ずつ判定し、要るのにない説明を差し戻すこと。"""

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.phases.plan import simulated


def planner(log, judge):
    def agent(options, prompt, services):
        title = options.output_format["schema"]["title"]
        data = simulated.respond(options, prompt, services)
        if title == "Outline":
            data["parts"] = data["parts"][:1]
            data["parts"][0]["chapters"] = data["parts"][0]["chapters"][:1]
        if title == "PlanReview":
            data["errors"] = []
            data["motion_checks"] = judge(prompt, sum(t == title for t, _ in log))
        log.append((title, prompt))
        return data

    return agent


async def test_explanation_that_needs_motion_goes_back_to_its_part(book, run_plan):
    def judge(prompt, times):
        checks = simulated.motion_checks(prompt)
        checks[0].update(clear_without_motion=times > 0, follow="入れ替わる並び")
        return checks

    log = []
    assert (await run_plan(book, planner(log, judge))).outcome == "planned"
    assert [t for t, _ in log] == [
        "Outline",
        "PartDetail",
        "PlanReview",
        "PartDetail",
        "PlanReview",
    ]
    assert "動かさないと分からない" in log[3][1] and "入れ替わる並び" in log[3][1]
    assert open_book(book).plan.latest_design()["unresolved"] == []


async def test_missing_judgement_is_asked_again(book, run_plan):
    log = []
    await run_plan(
        book, planner(log, lambda prompt, times: simulated.motion_checks(prompt)[times == 0 :])
    )
    reviews = [prompt for title, prompt in log if title == "PlanReview"]
    assert len(reviews) == 2 and "motion_checks" in reviews[1] and "1.1 #1" in reviews[1]


async def test_reviewer_who_never_judges_does_not_stop_the_book(book, run_plan):
    log = []
    assert (await run_plan(book, planner(log, lambda prompt, times: []))).outcome == "planned"
    reviews = sorted(open_book(book).paths.design_dir.glob("reviews/*.json"))
    assert any("判定がないまま" in path.read_text() for path in reviews)
