import json

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.book_files import BookFileStore
from evertome.generation.adapters.storage.plan import PlanStore
from evertome.generation.application.phases.plan import simulated
from evertome.generation.application.phases.plan.nodes import MAX_ROUNDS
from evertome.generation.domain.design import (
    Outline,
    PartDetail,
    check_outline,
    check_part,
    parts_needing_detail,
)
from evertome.generation.domain.layout import BookPaths


def spans(root, run_id="2*"):
    run_dir = sorted(BookPaths(root).runs_dir.glob(run_id))[-1]
    return [json.loads(line) for line in (run_dir / "spans.jsonl").read_text().splitlines()]


def agent_calls(root, run_id="2*") -> list[str]:
    return [
        span["name"].removeprefix("invoke_agent ")
        for span in spans(root, run_id)
        if span["name"].startswith("invoke_agent ")
    ]


async def test_plan_redoes_only_the_part_the_review_pointed_at(book, run_plan):
    report = await run_plan(book)

    assert (report.status, report.outcome) == ("completed", "planned")
    # 1 周目のレビューは p2 だけを指摘する → 2 周目は p2 だけ細分化し直す
    assert agent_calls(book) == [
        "planner_outline",
        "planner_detail",
        "planner_detail",
        "plan_reviewer",
        "planner_detail",
        "plan_reviewer",
    ]
    design = PlanStore(BookPaths(book)).latest_design()
    assert design["version"] == 1
    assert design["requirements_version"] == 1
    assert [part["part_id"] for part in design["parts"]] == ["p1", "p2"]
    assert design["unresolved"] == []


async def test_outline_errors_restart_from_the_outline(book, run_plan):
    reviews = iter(
        [
            {
                "errors": [
                    {"target": "outline", "location": "p1", "problem": "重なり", "fix": "分ける"}
                ],
                "summary": "構成",
            },
            {"errors": [], "summary": "通った"},
        ]
    )

    def responder(options, prompt, services):
        if options.output_format["schema"]["title"] == "PlanReview":
            return next(reviews)
        return simulated.respond(options, prompt, services)

    report = await run_plan(book, responder)

    assert report.outcome == "planned"
    calls = agent_calls(book)
    assert calls.count("planner_outline") == 2
    # 構成を直しても部の中身が変わらなければ、細分化はやり直さない（#130）
    assert calls.count("planner_detail") == 2


async def test_revised_outline_redoes_only_the_changed_part(book, run_plan):
    reviews = iter(
        [
            {
                "errors": [
                    {"target": "outline", "location": "p2", "problem": "狭い", "fix": "広げる"}
                ],
                "summary": "構成",
            },
            {"errors": [], "summary": "通った"},
        ]
    )
    outlines = 0

    def responder(options, prompt, services):
        nonlocal outlines
        title = options.output_format["schema"]["title"]
        if title == "PlanReview":
            return next(reviews)
        if title == "Outline":
            outlines += 1
            data = simulated.respond(options, prompt, services)
            if outlines == 2:
                data["parts"][1]["goal"] = "小さな仕組みを作り、運用まで回せる"
            return data
        return simulated.respond(options, prompt, services)

    report = await run_plan(book, responder)

    assert report.outcome == "planned"
    calls = agent_calls(book)
    assert calls.count("planner_detail") == 3
    assert calls[calls.index("planner_outline", 1) + 1 :].count("planner_detail") == 1


async def test_review_that_never_passes_is_recorded_and_does_not_stop(book, run_plan):
    def responder(options, prompt, services):
        if options.output_format["schema"]["title"] == "PlanReview":
            return {
                "errors": [
                    {
                        "target": "p1",
                        "location": "ch01",
                        "problem": "まだあいまい",
                        "fix": "具体にする",
                    }
                ],
                "summary": "だめ",
            }
        return simulated.respond(options, prompt, services)

    report = await run_plan(book, responder)

    assert report.outcome == "planned"
    assert agent_calls(book).count("plan_reviewer") == MAX_ROUNDS
    design = PlanStore(BookPaths(book)).latest_design()
    assert design["unresolved"][0]["problem"] == "まだあいまい"
    assert "まだあいまい" in BookPaths(book).issues_path.read_text()


async def test_broken_output_is_retried_then_gives_up(book, run_plan):
    def responder(options, prompt, services):
        return {"nonsense": True}

    report = await run_plan(book, responder)

    assert report.outcome == "failed"
    assert agent_calls(book) == ["planner_outline"] * 4


def stuck_on(part_id: str):
    """その部だけ、いつも壊れた出力を返す。"""

    def responder(options, prompt, services):
        data = simulated.respond(options, prompt, services)
        return {"nonsense": True} if data.get("part_id") == part_id else data

    return responder


async def test_failed_plan_continues_from_the_parts_that_are_left(book, run_plan):
    assert (await run_plan(book, stuck_on("p2"))).outcome == "failed"
    saved = PlanStore(BookPaths(book)).part("p1")

    report = await run_plan(book, lambda *a: _quiet(simulated.respond(*a)))
    assert report.outcome == "planned"
    assert agent_calls(book, report.run_id) == ["planner_detail", "plan_reviewer"]
    assert PlanStore(BookPaths(book)).part("p1") == saved

    # 確定したあとの計画し直しは、最初から
    report = await run_plan(book, lambda *a: _quiet(simulated.respond(*a)))
    assert agent_calls(book, report.run_id)[:3] == [
        "planner_outline",
        "planner_detail",
        "planner_detail",
    ]


async def test_changed_requirements_start_the_plan_over(book, run_plan):
    assert (await run_plan(book, stuck_on("p2"))).outcome == "failed"
    intake = open_book(book).intake
    intake.commit({**intake.latest(), "title": "別の本"})
    report = await run_plan(book, lambda *a: _quiet(simulated.respond(*a)))
    assert agent_calls(book, report.run_id)[0] == "planner_outline"


async def test_plan_that_failed_in_the_outline_starts_over(book, run_plan):
    assert (await run_plan(book, lambda *a: {"nonsense": True})).outcome == "failed"
    report = await run_plan(book, lambda *a: _quiet(simulated.respond(*a)))
    assert agent_calls(book, report.run_id)[0] == "planner_outline"


def _quiet(data):
    """レビューの指摘だけを空にする。"""
    return {**data, "errors": []} if "errors" in data else data


async def test_without_requirements_the_plan_does_not_start(tmp_path, run_plan):
    root = tmp_path / "empty"
    root.mkdir()
    report = await run_plan(root)
    assert report.outcome == "no_requirements"
    assert agent_calls(root) == []


async def test_a_second_plan_freezes_a_new_version(book, run_plan):
    await run_plan(book)
    await run_plan(book)
    assert [p.stem for p in BookFileStore(BookPaths(book)).design_versions()] == ["v001", "v002"]


def outline(**changes) -> Outline:
    data = simulated.outline('"title": "本"')
    data.update(changes)
    return Outline.model_validate(data)


def test_check_outline_finds_order_and_id_problems():
    data = simulated.outline('"title": "本"')
    data["parts"][0]["chapters"][0]["depends_on"] = ["ch02"]
    data["parts"][1]["chapters"][0]["id"] = "ch1"
    problems = check_outline(Outline.model_validate(data))
    assert any("あとの章 ch02" in p for p in problems)
    assert any("形が違う" in p for p in problems)
    assert check_outline(outline()) == []


def test_check_outline_finds_unusable_required_assets():
    asset = {
        "id": "AWS Icons",
        "title": "公式アイコン",
        "purpose": "構成図",
        "source": "https://example.com/icons",
        "steps": [],
        "files": "../*.svg",
        "chapters": ["ch99"],
    }
    problems = check_outline(outline(required_assets=[asset]))
    assert any("素材の ID の形が違う" in p for p in problems)
    assert any("確かめるファイルの形が使えない" in p for p in problems)
    assert any("人がやる手順がない" in p for p in problems)
    assert any("知らない章：ch99" in p for p in problems)
    fixed = {**asset, "id": "aws-icons", "steps": ["取ってくる"], "files": "**/*.svg"}
    assert check_outline(outline(required_assets=[{**fixed, "chapters": ["ch01"]}])) == []


def test_check_part_finds_missing_chapters():
    detail = PartDetail.model_validate(simulated.part_detail("対象の部：p1"))
    assert check_part(outline(), detail) == []
    detail.chapters.pop()
    assert any("ch02" in p for p in check_part(outline(), detail))


async def test_design_is_readable_as_documents(book, run_plan):
    from evertome.generation.application.books import plan_documents

    await run_plan(book)
    documents = {d["id"]: d for d in plan_documents(open_book(book))}
    assert set(documents) == {"design", "issues", "reviews"}
    design = documents["design"]["markdown"]
    assert "設計書 v001" in design
    assert "### ch04" in design and "**合格の条件**" in design
    assert "1 周目：誤り 1 件" in documents["reviews"]["markdown"]


async def test_documents_can_be_shown_in_english(book, run_plan):
    """表示の言葉（見出し・表の見出し・決まった文）は英語にもできる。本の中身はそのまま（#460）。"""
    from evertome.generation.application.books import plan_documents

    await run_plan(book)
    documents = {d["id"]: d for d in plan_documents(open_book(book), language="en")}
    assert documents["design"]["title"] == "Design doc"
    design = documents["design"]["markdown"]
    assert "Design doc v001 (from requirements v001)" in design
    assert "## Contents" in design and "| Part | Chapter | Title | Sections | Figures |" in design
    assert "**Acceptance criteria**" in design
    assert documents["reviews"]["title"] == "Plan reviews"
    assert "Round 1: 1 error" in documents["reviews"]["markdown"]
    for document in documents.values():
        if document["id"] != "issues":  # 決めきれなかったことはエージェントが書いた中身
            lines = document["markdown"].splitlines()
            words = [line for line in lines if line.startswith(("#", "|", "**"))]
            assert all("目次" not in line and "合格の条件" not in line for line in words)


def test_parts_needing_detail_is_every_part_without_a_previous_outline():
    assert parts_needing_detail(None, outline(), set()) == ["p1", "p2"]


def test_unchanged_outline_needs_no_detail_except_flagged_parts():
    assert parts_needing_detail(outline(), outline(summary="別の流れ"), set()) == []
    assert parts_needing_detail(outline(), outline(), {"p2", "outline"}) == ["p2"]


def test_changed_part_needs_detail_again():
    revised = outline()
    revised.parts[0].chapters[0].scope = "範囲を広げた"
    assert parts_needing_detail(outline(), revised, set()) == ["p1"]


def test_moved_chapter_numbers_redo_the_later_parts():
    revised = outline()
    moved = revised.parts[1].chapters.pop(0)
    revised.parts[0].chapters.append(moved)
    assert parts_needing_detail(outline(), revised, set()) == ["p1", "p2"]


def test_new_chapter_in_an_earlier_part_shifts_the_numbers_of_later_parts():
    revised = outline()
    added = revised.parts[0].chapters[0].model_copy(update={"id": "ch05"})
    revised.parts[0].chapters.insert(0, added)
    assert parts_needing_detail(outline(), revised, set()) == ["p1", "p2"]


def test_book_wide_rules_redo_every_part():
    assert parts_needing_detail(outline(), outline(conventions=["コードは Go"]), set()) == [
        "p1",
        "p2",
    ]


async def test_mechanical_retries_leave_review_budget_and_recheck_owner(book, run_plan):
    visits = []
    reviews = []

    def responder(options, prompt, services):
        schema = options.output_format["schema"]["title"]
        if schema == "PlanReview":
            reviews.append(prompt)
            if len(reviews) == 3:
                return dict(errors=[], summary="初見で解ける")
            return dict(
                errors=[
                    dict(
                        target="p2",
                        location="ch03",
                        problem=f"査読指摘{len(reviews)}",
                        fix="答えを隠す",
                    )
                ],
                summary="要修正",
            )
        data = simulated.respond(options, prompt, services)
        if schema == "PartDetail":
            visits.append((data["part_id"], prompt))
            if data["part_id"] == "p2" and sum(part == "p2" for part, _ in visits) <= 2:
                data["chapters"][0]["sections"][0]["points"][0]["practice"]["mode"] = "unknown"
        return data

    assert (await run_plan(book, responder)).outcome == "planned"
    assert [part for part, _ in visits] == ["p1"] + ["p2"] * 5
    assert len(reviews) == 3 and "査読指摘2" in reviews[-1]
    assert "査読指摘2" in visits[-1][1] and "査読指摘1" not in visits[-1][1]
    assert not open_book(book).plan.latest_design()["unresolved"]


async def test_machine_limit_preserves_last_unchecked_review(book, run_plan):
    reviews = 0

    def responder(options, prompt, services):
        nonlocal reviews
        schema = options.output_format["schema"]["title"]
        if schema == "PlanReview":
            reviews += 1
            return dict(
                errors=[dict(target="p2", location="ch03", problem=f"未確認{reviews}", fix="直す")],
                summary="残件あり",
            )
        data = simulated.respond(options, prompt, services)
        if schema == "PartDetail" and reviews == MAX_ROUNDS - 1:
            data["chapters"][0]["sections"][0]["points"][0]["practice"]["mode"] = "unknown"
        return data

    assert (await run_plan(book, responder)).outcome == "planned"
    assert reviews == MAX_ROUNDS - 1
    assert len(list((book / "runs").glob("*/quality-plan-*.json"))) == 2 * MAX_ROUNDS - 1
    issues = open_book(book).plan.latest_design()["unresolved"]
    assert len(issues) >= 2 and issues[-1]["problem"] == f"未確認{reviews}"
    assert all(i["problem"] != "未確認1" for i in issues)
