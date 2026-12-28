"""全体規約、教材の実表示、改稿で初めて判明した設計不備を同じ経路で確認。"""

import pytest
from book_fixtures import REQUIREMENTS
from tools import needs_tools

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.app import following, next_graph, respond
from evertome.generation.application.revisions import check_candidates
from evertome.generation.application.site.lessons import practice_problems
from evertome.generation.domain.design import Explanation, reader_errors

from .phases.revise.test_revise_loop import written_book
from .test_number_lines import fixture
from .test_review_returns import issue, run, scenario
from .test_series import sample


def series_plan(log, rule="", persist=False):
    def agent(options, prompt, s):
        role = options.output_format["schema"]["title"]
        log.append((role, prompt))
        obj = respond(options, prompt, s)
        if role == "Outline":
            obj["parts"] = obj["parts"][:1]
            obj["parts"][0]["chapters"] = obj["parts"][0]["chapters"][:1]
            obj["conventions"] = [rule] if rule and (persist or len(log) == 1) else []
        if role == "PartDetail":
            obj["chapters"][0]["sections"][0]["points"][0]["practice"] = sample()
        if role == "PlanReview":
            obj["errors"] = []
        return obj

    return agent


async def test_automatic_precision_goes_back_to_outline(book, run_plan):
    log = []
    await run_plan(book, series_plan(log, "割り切れない平均は小数第1位に丸める"))
    assert [k for k, _ in log] == ["Outline", "PartDetail", "Outline", "PartDetail", "PlanReview"]
    assert "小数" in log[2][1] and "conventions" in log[2][1]
    assert not open_book(book).plan.latest_design()["unresolved"]


@pytest.mark.parametrize(
    "rule", ["平均は必ず小数第1位まで表示", "平均は赤い三角、中央値は青いひし形"]
)
async def test_explicit_conflict_stays_held_through_finish(book, run_plan, rule):
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, dict(name="検査", simulate=True))
    s.intake.commit(dict(REQUIREMENTS, constraints=[rule]))
    log = []
    await run_plan(book, series_plan(log))
    assert any(
        e["target"] == "outline" and "要件未達" in e["problem"]
        for e in s.plan.latest_design()["unresolved"]
    )
    assert (await run(book, "write", respond)).outcome == "set_aside"
    assert s.progress.progress().find("ch01").attempts == 0
    assert not check_candidates(s)
    await run(book, "finish", respond)
    await run(book, "revise", respond)
    assert not s.paths.draft_path("ch01").exists()
    assert not any(i.source == "check" for i in s.revisions.items())


@pytest.mark.parametrize("kind", ["fix", "rewrite"])
async def test_revision_first_design_return(book, run_plan, kind):
    paths = await written_book(book, run_plan)
    s = open_book(book)
    before = paths.draft_path("ch01").read_bytes()
    item = s.revisions.add("human", ["ch01"], "説明を詳しく", kind=kind)

    def reject(options, prompt, services):
        obj = respond(options, prompt, services)
        if options.output_format["schema"]["title"] in ("RevisionContentReview", "ContentReview"):
            obj["errors"] = [issue("【設計】凡例と選択肢が逆")]
        return obj

    await run(book, "revise", reject)
    assert paths.draft_path("ch01").read_bytes() == before
    assert next_graph(s) == "plan"
    assert following(s, "revise", "completed") == "plan"
    log = []
    agent = scenario(log, [])
    await run(book, "plan", agent)
    assert "凡例と選択肢が逆" in log[0][1]
    assert next_graph(s) == "write"

    checked = []

    def verify(options, prompt, services):
        data = agent(options, prompt, services)
        title = options.output_format["schema"]["title"]
        if title in ("ContentReview", "CitationReview"):
            assert item.id in prompt and "説明を詳しく" in prompt
            checked.append(title)
            if len(checked) == 1:
                return data
            if len(checked) == 2:
                assert "元依頼の確認が不足" in prompt
            data["previous_error_checks"] = [
                dict(previous_error=item.id, fixed=True, note="設計と本文を再照合")
            ]
        return data

    assert (await run(book, "write", verify)).outcome == "written"
    assert checked == ["ContentReview", "ContentReview", "CitationReview"]
    assert s.revisions.find(item.id).status == "fixed"
    assert next_graph(s) == "finish"


def test_symbol_ownership():
    detail, point = fixture()
    point["practice"]["trials"][0].update(condition="平均は赤い三角", why="中央値は青いひし形")
    point["practice"]["trials"][0]["options"][0] = "▲ 平均"
    errors = " ".join(reader_errors(Explanation.model_validate(point), ""))
    assert all(k in errors for k in ("condition", "why", "options"))
    detail, _ = fixture()
    text = "<h2>1.1 距離</h2><p>距離の平均は◆、中央値は▲です。</p><!--material:1.1:1:series-->"
    assert not practice_problems(detail, text)
    assert not practice_problems(detail, text.replace("平均は◆、中央値は▲", "平均と中央値"))
    assert practice_problems(detail, text.replace("平均は◆", "平均は▲"))


async def test_recheck_missing_files_before_another_fixer(book, run_plan):
    paths = await written_book(book, run_plan)
    s = open_book(book)
    files = [paths.draft_path("ch01"), paths.references_path("ch01")]
    saved = {path: path.read_bytes() for path in files}
    for path in files:
        path.unlink()
    calls = []

    def repair(options, prompt, services):
        role = options.output_format["schema"]["title"]
        calls.append(role)
        if role == "RevisionFixerReport":
            for path, content in saved.items():
                path.write_bytes(content)
        return respond(options, prompt, services)

    assert (await run(book, "revise", repair)).outcome == "fixed"
    assert (
        calls.count("RevisionFixerReport")
        == calls.count("RevisionContentReview")
        == calls.count("RevisionCitationReview")
        == 1
    )
    assert [i.status for i in s.revisions.items() if i.source == "check"] == ["fixed", "declined"]


async def test_unchecked_history_is_not_a_current_error(book, run_plan):
    log = []
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, dict(name="履歴", simulate=True))
    agent = series_plan(log)

    def check(options, prompt, services):
        obj = agent(options, prompt, services)
        role = log[-1][0]
        if role == "PlanReview":
            obj["errors"] = [
                dict(target="p1", location="1.1", problem="上限100の説明", fix="上限を30へ")
            ]
        if role == "PartDetail":
            obj["chapters"][0]["sections"][0]["points"][0]["practice"]["series"]["high"] = 100
        if role == "PartDetail" and any(t == "PlanReview" for t, _ in log):
            ch = obj["chapters"][0]
            ch["sections"][0]["points"][0]["practice"]["series"]["high"] = 30
            ch["sections"][0]["points"][0]["fallback"] = "解答はdetailsに入れる"
        return obj

    await run_plan(book, check)
    unresolved = open_book(book).plan.latest_design()["unresolved"]
    assert any(e.get("changed") and e.get("status") == "unchecked" for e in unresolved)
    assert all("100" not in e["problem"] for e in unresolved if not e.get("status"))

    assert (await run(book, "write", respond)).outcome == "set_aside"
    await run(book, "finish", respond)

    def no_fixer(options, prompt, services):
        assert options.output_format["schema"]["title"] not in (
            "RevisionFixerReport",
            "WriterReport",
        )
        return respond(options, prompt, services)

    await run(book, "revise", no_fixer)
    # 仕上げ担当の一般の指摘は消さず保留。初稿や参考資料の欠損修復は作らない。
    assert all(i.source == "finish" and i.status == "needs_human" for i in s.revisions.items())
    assert not s.paths.draft_path("ch01").exists()
    assert not s.paths.references_path("ch01").exists()


@needs_tools("chromium", "tailwind")
async def test_revision_reviewers_correct_their_own_evidence(book, run_plan, monkeypatch):
    from evertome.entrypoints import bootstrap
    from evertome.generation.adapters.rendering.browser import BrowserRenderer

    monkeypatch.setattr(bootstrap, "BrowserRenderer", lambda **kw: BrowserRenderer(offline=True))
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, dict(name="実測"))
    log = []
    planner = series_plan(log)

    def plan(options, prompt, services):
        obj = planner(options, prompt, services)
        if log[-1][0] == "PartDetail" and sum(t == "PartDetail" for t, _ in log) == 1:
            obj["chapters"][0]["sections"][0]["points"][0]["practice"]["trials"][0]["condition"] = (
                "平均は赤い三角"
            )
        return obj

    await run_plan(book, plan)
    assert [t for t, _ in log] == ["Outline", "PartDetail", "PartDetail", "PlanReview"]
    calls = []

    def review(options, prompt, services):
        role = options.output_format["schema"]["title"]
        obj = respond(options, prompt, services)
        if role.startswith("Revision"):
            calls.append((role, prompt))
        if role in ("ContentReview", "RevisionContentReview") and "## 操作実測と査読" in prompt:
            actual = [8, 4.5]
            if role == "RevisionContentReview":
                n = sum(t == role for t, _ in calls)
                actual = [[8, 4], [8, 4, 8, 4.5], actual][n - 1]
            obj["learning_checks"] = [
                dict(
                    chapter="ch01",
                    id="learn-1-1-1",
                    anchor="待ち時間",
                    diagnosis="総和と順序",
                    transfer="偶数個の中央",
                    actual=actual,
                )
            ]
        if role == "RevisionCitationReview" and sum(t == role for t, _ in calls) == 1:
            obj["limitations"] = "差分がないため未確認"
        return obj

    assert (await run(book, "write", review)).outcome == "written"
    s.finish.mark_completed()
    s.revisions.add("human", ["ch01"], "説明を短く")
    assert (await run(book, "revise", review)).outcome == "fixed"
    assert [t for t, _ in calls] == ["RevisionFixerReport"] + ["RevisionContentReview"] * 3 + [
        "RevisionCitationReview"
    ] * 2
    for _, prompt in calls[2:4]:
        assert "問1=mean" in prompt and "問2=median" in prompt and "査読値" in prompt
    assert "章全体" in calls[-1][1] and "limitations" in calls[-1][1]


async def test_held_before_first_draft_resumes_after_rule_change(book, run_plan):
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, dict(name="保留", simulate=True))
    await run_plan(book, series_plan([], "平均は小数第1位", persist=True))
    assert (await run(book, "write", respond)).outcome == "set_aside"
    await run(book, "finish", respond)
    await run(book, "revise", respond)
    assert not s.paths.draft_path("ch01").exists()
    await run_plan(book, series_plan([]))
    assert not s.plan.latest_design()["unresolved"]
    assert next_graph(s) == "write"
    calls = []

    def agent(options, prompt, services):
        calls.append(options.output_format["schema"]["title"])
        return respond(options, prompt, services)

    await run(book, "write", agent)
    assert {"WriterReport", "ContentReview", "CitationReview"} <= set(calls)


async def test_review_of_whole_rule_redirects_from_part(book, run_plan):
    log = []
    planner = series_plan(log)

    def agent(options, prompt, services):
        obj = planner(options, prompt, services)
        if log[-1][0] == "PlanReview" and sum(t == "PlanReview" for t, _ in log) == 1:
            obj["errors"] = [
                dict(
                    target="p1", location="1.1", problem="全体規約の矛盾", fix="表示の決まりを統一"
                )
            ]
        return obj

    await run_plan(book, agent)
    assert [t for t, _ in log] == ["Outline", "PartDetail", "PlanReview", "Outline", "PlanReview"]
    assert "全体規約の矛盾" in log[3][1]


def test_explanation_and_displayed_value():
    from evertome.generation.domain.design import Practice, practice_errors

    obj = sample()
    obj["series"]["data"] = [2, 3, 4, 5, 6, 7]
    trial = obj["trials"][0]
    trial.update(values=[26], options=["4", "7.571429"], result="7.571429", why="平均は約7.6です。")
    obj["trials"][1].update(values=[0, 3])

    def issues():
        return practice_errors(Practice.model_validate(obj))

    assert any("why" in e and "7.571429" in e for e in issues())
    trial["why"] = "平均は約7.571429です。"
    assert not issues()
    detail, point = fixture()
    point["practice"]["trials"][0]["condition"] = "赤い三角が右に移る"
    assert any(e.startswith("【設計】") and "condition" in e for e in practice_problems(detail, ""))


def test_machine_ownership_and_neutral_phrases():
    from evertome.generation.application.review_returns import machine_findings
    from evertome.generation.domain.line_contract import LEGEND, wrong_mark, wrong_precision

    assert not wrong_mark(LEGEND)
    assert not wrong_precision("平均は小数第7位を四捨五入。入力の刻みは小数第1位。")
    findings = machine_findings(
        ["ch02：教材 ch02 learn-2-1-1 【組立】印", "ch02：【設計】全体規約の不一致", "ch02：本文"]
    )
    assert [(e["location"], e["owner"]) for e in findings] == [
        ("ch02", "assembly"),
        ("ch02", "outline"),
    ]


async def test_findings_survive_when_the_other_reviewer_keeps_failing(book, run_plan):
    """出典の検査が落ち続けても、内容の検査が見つけた設計の指摘は計画に届く。"""
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, dict(name="打ち切り", simulate=True))
    await run_plan(book)

    def broken(options, prompt, services):
        obj = respond(options, prompt, services)
        title = options.output_format["schema"]["title"]
        if title == "ContentReview" and "ch01" in prompt:
            obj["errors"] = [issue("【設計】単位の誤り")]
        return {"合わない": "形"} if title == "CitationReview" else obj

    await run(book, "write", broken)
    progress = s.progress.progress()
    assert progress
    ticket = progress.find("ch01").review_return
    assert [e["problem"] for e in ticket["issues"]] == ["【設計】単位の誤り"]
    assert next_graph(s) == "plan"
