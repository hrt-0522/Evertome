"""再計画で、名指しされた本全体の決まりだけを直す。"""

import pytest

from .test_review_returns import failed_book, run

OLD = "コードは Python 3.13"
NAMED = "【設計】【全体】本全体の決まりの「Python 3.13」が古い"


def planner(agent, rules, review=(), log=None):
    """構成役は rules に書き換え、計画のレビューは review を毎周返す。"""

    def respond(options, prompt, services):
        data = agent(options, prompt, services)
        title = options.output_format["schema"]["title"]
        if title == "Outline":
            data["conventions"] = rules
        if title == "PlanReview":
            data["errors"] = [dict(e) for e in review]
        if log is not None:
            log.append((title, prompt))
        return data

    return respond


async def test_a_named_rule_is_fixed_in_a_replan(book, run_plan):
    s, _, agent = await failed_book(book, run_plan, [NAMED, "【設計】単位"])
    assert s.plan.latest_design()["outline"]["conventions"] == [OLD]
    log = []
    await run(book, "plan", planner(agent, ["コードは Python 3.14"], log=log))
    assert s.plan.latest_design()["outline"]["conventions"] == ["コードは Python 3.14"]
    assert OLD in log[0][1].split("名指しした")[1]


@pytest.mark.parametrize("rules", [["別の決まり"], [OLD, "足した決まり"], []])
async def test_other_rules_stay_in_a_replan(book, run_plan, rules):
    """名指しがなければ変えない。行を足したり消したりもしない。"""
    named = len(rules) != 1
    problem = NAMED if named else "【設計】【全体】章構成"
    s, _, agent = await failed_book(book, run_plan, [problem, "【設計】単位"])
    await run(book, "plan", planner(agent, rules))
    assert s.plan.latest_design()["outline"]["conventions"] == [OLD]


async def test_a_rule_named_by_the_plan_review_is_fixed(book, run_plan):
    """章の査読が部だけに戻しても、計画のレビューが名指しした行は構成で直せる。"""
    s, _, agent = await failed_book(book, run_plan, ["【設計】単位"])
    finding = dict(target="p1", location="conventions[0]", problem="名前が古い", fix="新しくする")
    calls = []

    def respond(options, prompt, services):
        first = not any(t == "PlanReview" for t in calls)
        calls.append(options.output_format["schema"]["title"])
        return planner(agent, ["コードは Python 3.14"], [finding] if first else [])(
            options, prompt, services
        )

    version = s.plan.latest_design()["version"]
    await run(book, "plan", respond)
    design = s.plan.latest_design()
    assert design["version"] == version + 1
    assert design["outline"]["conventions"] == ["コードは Python 3.14"]


async def test_an_unfixable_rule_does_not_discard_the_chapter(book, run_plan):
    """どの行か分からない指摘は改善に残し、章の直しは通す。"""
    s, _, agent = await failed_book(book, run_plan, ["【設計】単位"])
    vague = dict(target="p1", location="ch01", problem="本全体の決まりが古い", fix="直す")
    version = s.plan.latest_design()["version"]
    assert (await run(book, "plan", planner(agent, [OLD], [vague]))).outcome == "planned"
    assert s.plan.latest_design()["version"] == version + 1
