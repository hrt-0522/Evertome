"""実グラフの査読から担当に戻し、再検査まで進める。"""

from dataclasses import replace

import pytest

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import book_app, make_runner, open_book
from evertome.generation.application.app import next_graph, respond
from evertome.generation.application.phases.write.simulated import chapter_in
from evertome.generation.application.revisions import set_aside_candidates
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.ledger import LedgerCandidate


async def run(book, graph, agent):
    app = replace(book_app(book, graph), simulation_responder=agent)
    return await make_runner(app, simulate=True, simulate_step=0).start(graph, {})


def issue(text):
    return dict(problem=text, location="1.1", reason=text + "の根拠", fix=text + "の修正案")


def scenario(log, problems, repeat=False):
    def agent(options, prompt, services):
        title = options.output_format["schema"]["title"]
        data = respond(options, prompt, services)
        if title == "PartDetail":
            log.append((data["part_id"], prompt))
            data["chapters"][0]["acceptance"].append(f"検査対象{len(log)}")
            data["chapters"][1]["acceptance"].append("対象外変更")
        elif title == "PlanReview":
            data["errors"] = []
            log.append(("plan_review", prompt))
        elif title == "Outline":
            log.append(("outline", prompt))
            data["parts"][0]["chapters"][0]["scope"] += "。要件の再確認"
        elif (
            title in ("WriterReport", "ContentReview", "CitationReview")
            and chapter_in(prompt) == "ch01"
        ):
            if title == "ContentReview" and (repeat or not any(t == title for t, _ in log)):
                data["errors"] = [issue(e) for e in problems]
            log.append((title, prompt))
        return data

    return agent


@pytest.mark.parametrize("reverse", [True, False])
async def test_mixed_feedback(book, run_plan, reverse):
    paths = BookPaths(book)
    write_json_atomic(paths.meta_path, {"name": "再検査", "simulate": True})
    await run_plan(book)
    log = []
    errors = ["【組立】表示", "【設計】選択肢", "本文の不足", "【設計】単位"]
    agent = scenario(log, errors[::-1] if reverse else errors)
    s = open_book(book)
    assert (await run(book, "write", agent)).outcome == "set_aside"
    assert next_graph(s) == "plan"
    other = paths.draft_path("ch02")
    other.write_text(other.read_text() + "<!--手修正-->")
    stamp = other.stat().st_mtime_ns
    log_before = len(log)
    assert (await run(book, "plan", agent)).outcome == "planned"
    assert [t for t, _ in log[log_before:]] == ["p1", "plan_review"]
    for i in (1, 3):
        assert errors[i] + "の修正案" in log[log_before][1]
    assert next_graph(s) == "write"
    assert (await run(book, "write", agent)).outcome == "set_aside"
    assert "本文の不足の修正案" in next(p for t, p in log[log_before:] if t == "WriterReport")
    assert other.stat().st_mtime_ns == stamp
    assert next_graph(s) == "finish"
    ch = s.progress.progress().find("ch01")
    assert ch.status == "needs_human" and "【組立】表示" in ch.note
    assert not set_aside_candidates(s)


async def failed_book(book, run_plan, errors, repeat=False, wrap=lambda agent: agent):
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, {"name": "再検査", "simulate": True})
    await run_plan(book)
    log = []
    agent = wrap(scenario(log, errors, repeat))
    assert (await run(book, "write", agent)).outcome == "set_aside"
    return s, log, agent


async def test_rejected_plan_does_not_replace_approved_design(book, run_plan):
    from evertome.generation.application.phases.plan.nodes import MAX_ROUNDS

    s, log, agent = await failed_book(book, run_plan, ["【設計】原因"])
    design = s.plan.latest_design()

    def reject(options, prompt, services):
        data = agent(options, prompt, services)
        if options.output_format["schema"]["title"] == "PlanReview":
            data["errors"] = [dict(target="p1", location="1.1", problem="未修正", fix="再設計")]
        return data

    await run(book, "plan", reject)
    assert sum(t == "plan_review" for t, _ in log) == MAX_ROUNDS
    assert s.plan.latest_design() == design and s.plan.part("p1").model_dump() == design["parts"][0]
    assert next_graph(open_book(book)) == "finish"
    assert not set_aside_candidates(s)
    held = s.progress.progress().find("ch01")
    assert "未修正" in held.note
    assert held.note_code == "plan_rejected" and "未修正" in held.note_values["errors"]


async def test_next_replan_starts_only_after_the_last_one_left_a_result(
    book, run_plan, monkeypatch
):
    """不成立で終わっても、戻せる章が残っていれば続ける。結果のない計画は繰り返さない。"""
    from evertome.generation.application import review_returns
    from evertome.generation.application.app import following

    s, _, agent = await failed_book(book, run_plan, ["【設計】原因"])

    def reject(options, prompt, services):
        data = agent(options, prompt, services)
        if options.output_format["schema"]["title"] == "PlanReview":
            data["errors"] = [dict(target="p1", location="1.1", problem="未修正", fix="再設計")]
        return data

    result = await run(book, "plan", reject)
    assert following(s, "plan", "completed", result.run_id) == "finish"
    monkeypatch.setattr(review_returns, "TOOL", "計画の途中で変わった道具")
    assert following(s, "plan", "completed", result.run_id) == "plan"
    assert following(s, "plan", "completed", "取り消された計画") is None


async def test_bounded_returns_reopen_and_approval_chain(book, run_plan, monkeypatch):
    from evertome.entrypoints import verify_learning
    from evertome.generation.adapters.fake.rendering import SimulatedRenderer

    monkeypatch.setattr(verify_learning, "BrowserRenderer", lambda **kw: SimulatedRenderer())
    from evertome.entrypoints.verify_learning import audit, plan_evidence
    from evertome.generation.application.review_returns import MAX_RETURNS

    s, log, agent = await failed_book(book, run_plan, ["【設計】手順"], True)
    for _ in range(MAX_RETURNS):
        assert next_graph(open_book(book)) == "plan"
        await run(book, "plan", agent)
        assert next_graph(open_book(book)) == "write"
        await run(book, "write", agent)
    assert next_graph(open_book(book)) == "finish"
    assert s.progress.progress().find("ch01").status == "needs_human"
    assert not set_aside_candidates(s)
    assert s.progress.progress().find("ch01").note_code == "plan_return_limit"
    report = audit(book)
    assert not report["passed"]
    plans = [p for p in report["planning"] if p.get("design")]
    assert len(plans) == 1 + MAX_RETURNS
    last = next(p for p in plans if p["design"] == report["design"])
    rows = [a for a in report["calls"] if a["outcome"] in ("passed", "done")]
    assert plan_evidence(last, report, rows)
    for plan in plans:
        assert not plan_evidence(last, report, [a for a in rows if a["run"] != plan["run"]])
    assert not plan_evidence(dict(last, parent=last["design"]), report, rows)
    assert not plan_evidence(dict(last, parent="unrelated"), report, rows)
    # 同じ秒に動いた計画の並びは決まらないので、順番ではなく番号で別の計画を選ぶ
    other = next(p for p in plans if p["run"] != last["run"])
    assert not plan_evidence(dict(last, run=other["run"]), report, rows)


async def test_outline_and_detail_roles_and_reinspection(book, run_plan):
    s, log, agent = await failed_book(
        book, run_plan, ["【設計】【全体】章構成", "【設計】単位", "通常"]
    )
    log.clear()

    def repaired(options, prompt, services):
        data = agent(options, prompt, services)
        if options.output_format["schema"]["title"] == "ContentReview":
            data["errors"] = []
        return data

    await run(book, "plan", repaired)
    assert [k for k, _ in log] == ["outline", "p1", "plan_review"]
    assert "章構成の修正案" in log[0][1] and "単位の修正案" in log[1][1]
    assert (await run(book, "write", repaired)).outcome == "written"
    assert [k for k, _ in log[3:]] == ["WriterReport", "ContentReview", "CitationReview"]
    assert s.progress.progress().find("ch01").status == "passed"


@pytest.mark.parametrize("change", ["requirements", "draft", "stop"])
async def test_cancel_stale_repair(book, run_plan, change):
    from evertome.generation.application.app import following

    s, log, agent = await failed_book(book, run_plan, ["【設計】原因"])

    def interrupt(options, prompt, services):
        result = agent(options, prompt, services)
        if options.output_format["schema"]["title"] == "PlanReview":
            if change == "requirements":
                s.intake.commit(dict(s.intake.latest(), title="別の要件"))
            elif change == "draft":
                s.paths.draft_path("ch01").write_text("手修正")
            else:
                s.paths.stop_file.touch()
        return result

    await run(book, "plan", interrupt)
    assert s.plan.latest_design()["version"] == 1
    assert not set_aside_candidates(s)
    if change == "stop":
        assert following(s, "plan", "completed") is None
    elif change == "draft":
        assert s.paths.draft_path("ch01").read_text() == "手修正"
        assert next_graph(s) == "finish"
    else:
        assert next_graph(s) == "plan"


@pytest.mark.parametrize("auto", [True, False])
async def test_verification_uses_finish_and_auto_rewrite(book, run_plan, monkeypatch, auto):
    from evertome.entrypoints import verify_learning

    s, log, agent = await failed_book(book, run_plan, ["本文の誤り"], True)
    write_json_atomic(s.paths.meta_path, {"name": "再検査", "simulate": True, "auto_revise": auto})
    phases = []

    def runner(app, simulate):
        phases.append(app.entry_graph)
        return make_runner(app, simulate=True, simulate_step=0)

    monkeypatch.setattr(verify_learning, "make_runner", runner)
    await verify_learning.drive(book)
    assert phases == (["finish", "revise"] if auto else ["finish"])
    assert s.finish.completed()
    assert s.progress.progress().find("ch01").status == ("passed" if auto else "needs_human")


async def test_drive_keeps_assembly_and_repairs_citations(book, run_plan, monkeypatch):
    from evertome.entrypoints import verify_learning
    from evertome.generation.application.app import following

    s = open_book(book)
    write_json_atomic(s.paths.meta_path, {"name": "再検査", "simulate": True})
    await run_plan(book)
    log = []
    agent = scenario(log, ["【組立】表示", "【設計】単位"])
    phases = []

    def mixed(options, prompt, services):
        data = agent(options, prompt, services)
        if (
            options.output_format["schema"]["title"] == "CitationReview"
            and chapter_in(prompt) == "ch01"
            and len(phases) == 1
        ):
            data["errors"] = [issue("出典を再確認")]
        return data

    def runner(app, simulate):
        phases.append(app.entry_graph)
        return make_runner(replace(app, simulation_responder=mixed), simulate=True, simulate_step=0)

    monkeypatch.setattr(verify_learning, "make_runner", runner)
    await verify_learning.drive(book)
    assert phases == ["write", "plan", "write", "finish", "revise"]
    assert [name for name, _ in log] == [
        "WriterReport",
        "ContentReview",
        "CitationReview",
        "p1",
        "plan_review",
        "WriterReport",
        "ContentReview",
        "CitationReview",
    ]
    assert "出典を再確認の修正案" in log[5][1]
    assert s.finish.completed()
    assert s.progress.progress().find("ch02").status == "passed"
    ch = s.progress.progress().find("ch01")
    assert ch.status == "needs_human" and "【組立】表示の根拠" in ch.note
    assert {e["review"] for e in ch.review_return["history"][0]["issues"]} == {
        "content",
        "citations",
    }
    assert following(s, "revise", "completed") is None
    await verify_learning.drive(book)
    assert len(phases) == 5


async def test_only_assembly_and_text_retries_writer_once(book, run_plan):
    s, log, _ = await failed_book(book, run_plan, ["【組立】表示", "本文の不足"])
    assert [role for role, _ in log] == ["WriterReport", "ContentReview", "CitationReview"] * 2
    assert "本文の不足" in log[3][1]
    assert next_graph(s) == "finish" and not set_aside_candidates(s)
    assert "【組立】表示の根拠" in s.progress.progress().find("ch01").note


async def test_after_approval_manual_edit_is_held(book, run_plan):
    s, log, agent = await failed_book(book, run_plan, ["【設計】単位"])
    await run(book, "plan", agent)
    log.clear()
    draft = s.paths.draft_path("ch01")
    draft.write_text("手で直した本文")
    assert (await run(book, "write", agent)).outcome == "set_aside"
    assert not log and draft.read_text() == "手で直した本文"
    assert next_graph(s) == "finish" and not set_aside_candidates(s)


async def test_outline_only_uses_parent_details(book, run_plan, monkeypatch):
    from evertome.entrypoints import verify_learning as v
    from evertome.generation.adapters.fake.rendering import SimulatedRenderer

    monkeypatch.setattr(v, "BrowserRenderer", lambda **kw: SimulatedRenderer())
    s, log, agent = await failed_book(book, run_plan, ["【設計】【全体】章の範囲"])
    log.clear()
    await run(book, "plan", agent)
    assert [r for r, _ in log] == ["outline", "plan_review"]
    await run(book, "write", agent)
    report = v.audit(book)
    last = next(p for p in report["planning"] if p.get("design") == report["design"])
    rows = [r for r in report["calls"] if r["outcome"] in ("done", "passed")]
    assert v.plan_evidence(last, report, rows)
    for role in ("planner_outline", "planner_detail", "plan_reviewer"):
        assert not v.plan_evidence(last, report, [r for r in rows if r["role"] != role])
    assert not v.plan_evidence(
        last, report, [dict(r, round=99) if r["role"] == "planner_detail" else r for r in rows]
    )


async def test_replanning_sees_what_chapters_decided(book, run_plan):
    """付録や仕上げが決めた書き方を、計画の役とレビュー役が知らないと、また章の検査で落ちる。"""
    s, log, agent = await failed_book(book, run_plan, ["【設計】単位の誤り"])
    candidate = LedgerCandidate(
        kind="表記", subject="償却", value="O(1)（償却）", avoid=["償却 O(1)"], basis="付録"
    )
    s.ledger.merge("appB", [candidate])
    log.clear()
    await run(book, "plan", agent)
    prompts = {title: prompt for title, prompt in log}
    assert prompts.keys() >= {"p1", "plan_review"}
    assert all("| 償却 | O(1)（償却） | 償却 O(1) | appB |" in p for p in prompts.values())
    assert all("本全体の決まり 1 |" not in p for p in prompts.values())
