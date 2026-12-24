"""同じ査読結果を執筆・部分改稿・章の再執筆で再現する。"""

import pytest

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.app import next_graph, respond
from evertome.generation.application.phases.write.simulated import chapter_in

from ..phases.revise.test_revise_loop import written_book
from .test_review_returns import issue, run, scenario


@pytest.mark.parametrize("mode", ["write", "fix", "rewrite"])
@pytest.mark.parametrize("tags", ["【組立】【設計】【全体】", "【全体】【設計】【組立】"])
async def test_mixed_roles(book, run_plan, mode, tags):
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, dict(name="再検査", simulate=True))
    if mode == "write":
        await run_plan(book)
    else:
        await written_book(book, run_plan)
        item = s.revisions.add("human", ["ch01"], "根拠の照合", kind=mode)
    log = []

    def reject(options, prompt, services):
        data = respond(options, prompt, services)
        if options.output_format["schema"]["title"] in (
            "ContentReview",
            "CitationReview",
            "RevisionContentReview",
            "RevisionCitationReview",
        ):
            assert "assignments" in prompt and "先頭に【設計】" not in prompt
        if options.output_format["schema"]["title"] in (
            "RevisionContentReview",
            "ContentReview",
        ) and (mode != "write" or chapter_in(prompt) == "ch01"):
            data["errors"] = [issue(tags + "受入条件を修正"), issue("【組立】表示不良")]
        return data

    await run(book, "write" if mode == "write" else "revise", reject)
    ch = s.progress.progress().find("ch01")
    assert next_graph(s) == "plan"
    assert {e["owner"] for e in ch.review_return["issues"]} == {"assembly", "outline"} | (
        {"writer"} if mode != "write" else set()
    )
    agent = scenario(log, [])
    await run(book, "plan", agent)
    assert log[0][0] == "outline"
    assert next_graph(s) == "write"
    checked = []

    def verify(options, prompt, services):
        data = agent(options, prompt, services)
        title = options.output_format["schema"]["title"]
        if (
            mode != "write"
            and title in ("ContentReview", "CitationReview")
            and chapter_in(prompt) == "ch01"
        ):
            checked.append(title)
            data["previous_error_checks"] = [
                dict(previous_error=item.id, fixed=True, note="根拠を照合しました")
            ]
        return data

    await run(book, "write", verify)
    if mode != "write":
        assert set(checked) == {"ContentReview", "CitationReview"}
        assert s.revisions.find(item.id).status == "needs_human"
    routing = s.chapter_rounds.latest_round_file("ch01", "routing")
    assert routing["action"] == "hold"
    assert {e["owner"] for e in routing["issues"]} == {"assembly"}
    ch = s.progress.progress().find("ch01")
    assert ch.status == "needs_human" and "表示不良" in ch.note


async def test_multi_page_revision_targets_and_resume(book, run_plan):
    paths = await written_book(book, run_plan)
    s = open_book(book)
    before = {ch: paths.draft_path(ch).read_bytes() for ch in ["ch01", "ch02"]}
    item = s.revisions.add("human", list(before), "両方を精査")

    attempts = []

    def reject(options, prompt, services):
        data = respond(options, prompt, services)
        if options.output_format["schema"]["title"] == "RevisionContentReview":
            attempts.append(prompt)
            if len(attempts) == 1:
                data["errors"] = [
                    dict(issue("範囲外"), assignments=[dict(owner="outline", chapter="ch99")])
                ]
                return data
            data["errors"] = [
                dict(
                    issue("条件の出所"),
                    location="共通",
                    assignments=[
                        dict(owner="detail", chapter="ch01"),
                        dict(owner="assembly", chapter="ch02"),
                    ],
                )
            ]
        return data

    await run(book, "revise", reject)
    assert len(attempts) == 2 and "assignments" in attempts[1]
    resumed = open_book(book)
    from evertome.generation.application.phases.plan.nodes import design_feedback

    feedback = design_feedback(resumed, 1)
    assert [e["location"] for e in feedback if e["problem"] == "条件の出所"] == ["ch01 共通"]
    assert next_graph(resumed) == "plan"
    for key, role in [("ch01", "detail"), ("ch02", "assembly")]:
        assert paths.draft_path(key).read_bytes() == before[key]
        ticket = resumed.progress.progress().find(key).review_return
        assert len(ticket["issues"]) == 1
        e = ticket["issues"][0]
        assert e["owner"] == role and e["chapter"] == key
        assert e["source"]["revision"] == item.id and e["source"]["attempt"] == 1
        assert e["source"]["design"] == "v001" and e["source"]["materials"]
    log = []
    agent = scenario(log, [])
    await run(book, "plan", agent)
    assert [name for name, _ in log] == ["p1", "plan_review"]
    assert next_graph(open_book(book)) == "write"
    await run(book, "write", agent)
    progress = s.progress.progress()
    assert progress.find("ch01").status == "passed"
    assert progress.find("ch02").status == "needs_human"
    assert s.revisions.find(item.id).status == "needs_human"


async def test_resume_legacy_held_ticket_and_keep_limit(book, run_plan):
    from .test_review_returns import failed_book

    s, log, agent = await failed_book(book, run_plan, ["【組立】表示"])
    with s.lock.hold():
        progress = s.progress.progress()
        ticket = progress.find("ch01").review_return
        original = dict(
            issue("【組立】【設計】【全体】受入条件"), owner="assembly", review="content"
        )
        ticket["issues"] = [original, original]
        s.progress.save_progress(progress)
    assert next_graph(open_book(book)) == "plan"
    log.clear()
    await run(book, "plan", agent)
    assert log[0][0] == "outline"
    ch = s.progress.progress().find("ch01")
    assert len(ch.review_return["history"]) == 1
    assert len(ch.review_return["history"][0]["issues"]) == 2
    await run(book, "write", agent)
    assert s.progress.progress().find("ch01").status == "needs_human"
    assert next_graph(open_book(book)) == "finish"


async def test_repeated_obstacle_uses_latest_evidence(book, run_plan):
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, dict(name="再検査", simulate=True))
    await run_plan(book)
    rounds = []

    def agent(options, prompt, services):
        data = respond(options, prompt, services)
        if (
            options.output_format["schema"]["title"] == "ContentReview"
            and chapter_in(prompt) == "ch01"
        ):
            rounds.append(prompt)
            data["errors"] = [
                issue("【組立】表示"),
                issue("原稿" if len(rounds) == 1 else "【組立】【設計】【全体】表示"),
            ]
        return data

    await run(book, "write", agent)
    assert len(rounds) == 2 and next_graph(s) == "plan"
    record = s.chapter_rounds.latest_round_file("ch01", "routing")
    assert record["action"] == "replan" and len(record["issues"]) == 2
    assert {e["owner"] for e in record["issues"]} == {"assembly", "outline"}
    assert {e["source"]["round"] for e in record["issues"]} == {2}
    assert {e["source"]["round"] for e in record["previous"]} == {1}


async def test_stop_after_review_and_resume_checkpoint(book, run_plan):
    from dataclasses import replace

    from evertome.entrypoints.bootstrap import book_app, make_runner

    s = open_book(book)
    s.meta.update(name="再開", simulate=True)
    await run_plan(book)
    seen = []

    def interrupt(options, prompt, services):
        data = respond(options, prompt, services)
        if (
            options.output_format["schema"]["title"] == "ContentReview"
            and chapter_in(prompt) == "ch01"
        ):
            seen.append("content")
            data["errors"] = [
                dict(
                    issue("受け入れ条件と表示"),
                    assignments=[dict(owner="assembly"), dict(owner="outline")],
                )
            ]
            s.paths.stop_file.touch()
        return data

    def runner():
        app = replace(book_app(book, "write"), simulation_responder=interrupt)
        return make_runner(app, simulate=True, simulate_step=0)

    first = await runner().start("write", {})
    assert first.status == "stopped"
    s.paths.stop_file.unlink(missing_ok=True)
    resumed = await runner().resume(first.run_id)
    assert resumed.status == "completed" and seen == ["content"]
    assert next_graph(open_book(book)) == "plan"
    issues = s.progress.progress().find("ch01").review_return["issues"]
    assert {e["owner"] for e in issues} == {"outline", "assembly"}
    assert all(e["source"]["run"] == first.run_id for e in issues)
