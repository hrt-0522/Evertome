"""戻った章だけを直す再計画は、直せない章への指摘で止まらない。"""

import json

from evertome.generation.application.app import next_graph
from evertome.generation.application.phases.plan import nodes

from .test_review_returns import failed_book, run


def reviewed_with(agent, location):
    def review(options, prompt, services):
        data = agent(options, prompt, services)
        if options.output_format["schema"]["title"] == "PlanReview":
            data["errors"] = [
                dict(target="p1", location=location, problem="言い回し", fix="書き直す")
            ]
        return data

    return review


def record(book, name):
    (path,) = (p for p in (book / "runs").glob(f"*/{name}*.json"))
    return json.loads(path.read_text(encoding="utf-8"))


async def test_review_of_another_chapter_is_recorded_without_rejecting(book, run_plan):
    s, log, agent = await failed_book(book, run_plan, ["【設計】原因"])
    log.clear()
    await run(book, "plan", reviewed_with(agent, "ch02 2.1 #1"))
    assert [t for t, _ in log] == ["p1", "plan_review"]
    assert next_graph(s) == "write"
    saved = record(book, "repair-review-")
    assert saved["errors"] == [] and any("ch02 2.1 #1" in x for x in saved["improvements"])


async def test_review_of_the_returned_chapter_still_counts(book, run_plan):
    s, _, agent = await failed_book(book, run_plan, ["【設計】原因"])
    await run(book, "plan", reviewed_with(agent, "ch01 1.1 と ch02 2.1 の重なり"))
    assert next_graph(s) == "finish"


async def test_new_check_on_another_chapter_does_not_reject(book, run_plan, monkeypatch):
    s, log, agent = await failed_book(book, run_plan, ["【設計】原因"])
    log.clear()
    original = nodes.machine_errors

    def stricter(store, style=""):
        return original(store, style) + [
            dict(target="p1", location="ch02 2.1 #1", problem="新しい検査", fix="直す"),
            dict(target="p2", location="ch03 3.1 #1", problem="新しい検査", fix="直す"),
        ]

    monkeypatch.setattr(nodes, "machine_errors", stricter)
    await run(book, "plan", agent)
    assert [t for t, _ in log] == ["p1", "plan_review"]
    assert next_graph(s) == "write"
    outside = [
        json.loads(p.read_text())["outside"] for p in (book / "runs").glob("*/quality-plan-1.json")
    ]
    assert [len(x) for x in outside if x] == [2]
