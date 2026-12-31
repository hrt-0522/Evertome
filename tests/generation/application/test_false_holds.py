"""直っている章を、道具の都合で不合格のまま止めない（ADR 0125）。"""

from xml.etree import ElementTree

import pytest
from generation.application.test_review_returns import failed_book, issue, run

from evertome.generation.adapters.rendering.learning import same_steps
from evertome.generation.application import review_returns
from evertome.generation.application.app import next_graph
from evertome.generation.application.checks import missing_figures
from evertome.generation.application.site import quality
from evertome.generation.application.site.lessons import diagram
from evertome.generation.domain.design import Diagram
from evertome.generation.domain.layout import BookPaths

PASSED = {"passed": True, "scope": "章全体", "limitations": "", "errors": []}


@pytest.mark.parametrize(
    "words", ["左の 1024 番地から 8 バイト ずつ 数える", "O(n log n) で 並べる"]
)
def test_a_wrapped_diagram_matches_its_design(tmp_path, words):
    paths = BookPaths(tmp_path)
    spec = Diagram(labels=[words * 2, "終わる"], branches=[words * 2, "別の道"], description="流れ")
    diagram(paths, "flow", spec)
    tree = ElementTree.parse(paths.images_dir / "flow.svg")
    assert same_steps(tree, spec)
    assert not same_steps(tree, spec.model_copy(update={"labels": ["違う手順", "終わる"]}))
    assert not same_steps(tree, spec.model_copy(update={"branches": ["違う枝", "別の道"]}))


def test_a_recorded_limit_is_not_a_failure():
    limited = {**PASSED, "limitations": "実機の画面は見ていない"}
    assert quality.review_errors("ch01", [], limited, limited) == []
    assert quality.review_errors("ch01", [], PASSED, {**PASSED, "passed": False})
    assert quality.review_errors("ch01", [], PASSED, {**PASSED, "scope": " "})


def test_a_recorded_limit_is_not_asked_about_again():
    # 聞き直しても合格は変わらず、検査の時間だけが倍になっていた
    limited = {**PASSED, "limitations": "実機の画面は見ていない"}
    reports = {"ch01": {}}
    assert not quality.evidence_hint({}, reports, "citations", limited)
    assert quality.evidence_hint({}, reports, "citations", {**PASSED, "scope": ""})


def answering(agent, fixed, note="いまの図で 1024 は 1 行"):
    """1 回目に【組立】を指摘し、次に聞かれたら ID で答える検査役。"""

    def reviewer(options, prompt, services):
        data = agent(options, prompt, services)
        title = options.output_format["schema"]["title"]
        key = review_returns.assembly_id(issue("【組立】表示"))
        if title == "ContentReview" and key in prompt:
            data["previous_error_checks"] = [dict(previous_error=key, fixed=fixed, note=note)]
        return data

    return reviewer


@pytest.mark.parametrize(
    ("fixed", "note", "status"),
    [
        (True, "いまの図で確認", "passed"),
        (True, " ", "needs_human"),
        (False, "残る", "needs_human"),
    ],
)
async def test_an_old_assembly_finding_is_checked_again(book, run_plan, fixed, note, status):
    s, _, agent = await failed_book(book, run_plan, ["【組立】表示", "【設計】単位"])
    await run(book, "plan", agent)
    await run(book, "write", answering(agent, fixed, note))
    assert s.progress.progress().find("ch01").status == status


@pytest.mark.parametrize(("again", "status"), [(False, "passed"), (True, "needs_human")])
async def test_a_cleared_assembly_finding_stays_cleared(book, run_plan, again, status):
    """1 周目に直ったと答えた指摘は、本文の直しで 2 周目に入っても残りに戻らない。"""
    s, _, agent = await failed_book(book, run_plan, ["【組立】表示", "【設計】単位"])
    await run(book, "plan", agent)
    prompts = []

    def reviewer(options, prompt, services):
        data = answering(agent, True)(options, prompt, services)
        if options.output_format["schema"]["title"] == "ContentReview" and "ch01" in prompt:
            prompts.append(prompt)
            if len(prompts) == 1:
                data["errors"] = [issue("本文の不足")]
            else:
                data["previous_error_checks"] = []
                data["errors"] = [issue("【組立】表示")] if again else []
        return data

    await run(book, "write", reviewer)
    asked = "## 前に出た【組立】の指摘"
    assert asked in prompts[0] and asked not in prompts[1]
    assert s.progress.progress().find("ch01").status == status


def test_machine_findings_are_not_carried_over():
    old = dict(issue("【組立】手順か分岐が不一致"), owner="assembly", review="machine")
    seen = dict(issue("【組立】表示"), owner="assembly", review="content")
    context = {"returned": [old, seen], "review_issues": [seen]}
    assert review_returns.assembly_findings(context) == [seen]


async def test_a_new_tool_judges_a_held_chapter_once(book, run_plan, monkeypatch):
    s, log, agent = await failed_book(book, run_plan, ["【組立】表示"])
    chapter = s.progress.progress().find("ch01")
    assert chapter.status == "needs_human" and chapter.review_return["state"] == "held"
    before = len(log)
    await run(book, "write", agent)
    assert len(log) == before  # 道具が同じなら、同じ結果になるので動かさない

    monkeypatch.setattr(review_returns, "TOOL", "直した道具")
    await run(book, "write", agent)
    assert [t for t, _ in log[before:]] == ["WriterReport", "ContentReview", "CitationReview"]
    assert s.progress.progress().find("ch01").status == "needs_human"  # 答えがなければ残る
    await run(book, "write", agent)
    assert len(log) == before + 3

    monkeypatch.setattr(review_returns, "TOOL", "さらに直した道具")
    await run(book, "write", answering(agent, True))
    assert s.progress.progress().find("ch01").status == "passed"
    assert next_graph(s) == "finish"


async def test_a_new_tool_leaves_edited_chapters_alone(book, run_plan, monkeypatch):
    s, log, agent = await failed_book(book, run_plan, ["【組立】表示"])
    s.paths.draft_path("ch01").write_text("手で直した本文")
    monkeypatch.setattr(review_returns, "TOOL", "直した道具")
    log.clear()
    await run(book, "write", agent)
    assert not log and s.paths.draft_path("ch01").read_text() == "手で直した本文"


@pytest.mark.parametrize(
    ("problem", "location", "expected"),
    [
        ("計算量が保証された", "【設計】4.8 の補足", ("detail", "4.8 の補足")),
        ("章の範囲が違う", "【設計】【全体】第 4 章", ("outline", "第 4 章")),
        ("図が割れている", "2.1 の図【組立】", ("assembly", "2.1 の図")),
        ("【設計】枝がない", "3.5", ("detail", "3.5")),
        ("説明が足りない", "3.5", ("writer", "3.5")),
    ],
)
def test_a_mark_in_the_place_still_decides_who_fixes(problem, location, expected):
    error = dict(problem=problem, location=location, reason="根拠", fix="直し方")
    found = review_returns.findings({"errors": [error]}, "citations")[0]
    assert (found["owner"], found["location"]) == expected
    assert problem in found["problem"]


def test_figures_made_by_the_tool_are_counted(tmp_path):
    def point(**shown):
        return dict(topic="流れ", goal="追える", **shown)

    detail = dict(
        figures=[{"id": f"fig-05-{i}"} for i in range(3)],
        sections=[dict(points=["文だけ", point(svg={"labels": []}), point(stage={"code": ""})])],
    )
    assert missing_figures(detail, drawn=0) == "図が設計書の 3 枚に対して 2 枚しかない"
    assert missing_figures(detail, drawn=1) == ""
    assert missing_figures(dict(figures=[{}], sections=[]), drawn=0)


async def test_a_held_chapter_is_judged_after_others_are_replanned(book, run_plan, monkeypatch):
    s, log, agent = await failed_book(book, run_plan, ["【組立】表示", "本文の不足"])
    design = s.plan.latest_design()
    monkeypatch.setattr(review_returns, "TOOL", "直した道具")
    progress = s.progress.progress()
    chapter = progress.find("ch01")
    design["parts"][0]["chapters"][1]["acceptance"].append("別の章だけの変更")
    assert review_returns.reopen(s, chapter, design)
    assert chapter.status == "todo" and review_returns.unchanged(s, chapter, design)


def test_reviewers_get_the_list_of_every_check_to_return():
    """返す教材の一覧がないと、直しに関係のない教材を省き、検査がはじめからやり直しになる（#773）。"""
    practice = {"mode": "compare", "anchor": "待ち時間"}
    point = {"practice": practice, "fallback": "表"}
    section = {"id": "5.1", "points": [point, "説明だけ", point]}
    chapter = {"chapter_id": "ch05", "quality_version": 2, "sections": [section]}
    text = quality.instructions({"ch05": {}}, {"parts": [{"chapters": [chapter]}]})
    listing = text[: text.index('{"ch05"')]
    assert "全部で 2 件" in listing and "省かない" in listing
    assert '- chapter="ch05" id="learn-5-1-1" anchor="待ち時間"' in listing
    assert '- chapter="ch05" id="learn-5-1-3" anchor="待ち時間"' in listing
