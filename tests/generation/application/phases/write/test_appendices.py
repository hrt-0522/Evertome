"""計画した付録を、章のあと・表紙の前に、章と同じ手順で書く（ADR 0126）。"""

import json

from generation.application.test_review_returns import run

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application import review_returns
from evertome.generation.application.app import next_graph, respond
from evertome.generation.application.checks import chapter_plan, manuscript_problems
from evertome.generation.application.phases.write.simulated import chapter_in
from evertome.generation.domain.design import page_number
from evertome.generation.domain.layout import BookPaths

ITEMS = [
    {"id": "appA", "title": "動かし方", "scope": "コードを手元で動かす手順"},
    {"id": "appB", "title": "早見表", "scope": "計算量の一覧"},
]


def with_appendices(agent=respond):
    def planned(options, prompt, services):
        data = agent(options, prompt, services)
        if options.output_format["schema"]["title"] == "Outline":
            data["appendices"] = ITEMS
        return data

    return planned


async def planned_book(book, run_plan):
    write_json_atomic(BookPaths(book).meta_path, {"name": "付録", "simulate": True})
    await run_plan(book, with_appendices())
    return open_book(book)


async def test_appendices_are_written_after_chapters_and_before_the_cover(book, run_plan):
    s = await planned_book(book, run_plan)
    order = []

    def watch(options, prompt, services):
        if options.output_format["schema"]["title"] == "WriterReport":
            order.append(chapter_in(prompt))
            if order[-1] == "appA":
                assert "付録 A" in prompt and "コードを手元で動かす手順" in prompt
                assert "<!--CODE-INDEX-->" in prompt
        return respond(options, prompt, services)

    report = await run(book, "write", watch)
    pages = list(dict.fromkeys(order))
    assert pages[-3:] == ["appA", "appB", "index"]
    progress = s.progress.progress()
    assert [page.status for page in progress.appendices] == ["passed", "passed"]
    assert sum(progress.counts().values()) == len(progress.chapters)
    assert report.status == "completed" and next_graph(s) == "finish"
    index = s.paths.site_dir / "index.html"
    assert 'href="chapters/appA.html"' in index.read_text()

    order.clear()
    await run(book, "write", watch)
    assert order == []


async def test_a_book_without_the_step_writes_them_next_time(book, run_plan):
    """この工程より前に書き始めた本も、次に執筆を始めたときに付録を書く。"""
    s = await planned_book(book, run_plan)
    await run(book, "write", respond)
    saved = json.loads(s.paths.progress_path.read_text())
    saved.pop("appendices")
    s.paths.progress_path.write_text(json.dumps(saved, ensure_ascii=False))
    for page in ("appA", "appB"):
        s.paths.draft_path(page).unlink()
    await run(book, "write", respond)
    assert [p.status for p in s.progress.progress().appendices] == ["passed", "passed"]
    assert s.paths.draft_path("appA").exists()


async def test_an_imported_appendix_is_left_as_it_is(book, run_plan):
    s = await planned_book(book, run_plan)
    s.paths.chapter_dir("appA").mkdir(parents=True)
    s.paths.draft_path("appA").write_text("<h2>A.1　取り込んだ付録</h2>")
    await run(book, "write", respond)
    assert "取り込んだ付録" in s.paths.draft_path("appA").read_text()
    assert s.progress.progress().find("appA").status == "passed"


async def test_a_held_cover_is_judged_again_by_a_new_tool(book, run_plan, monkeypatch):
    """表紙の設計はプログラムが作るので、設計の指摘でも計画には戻せない。"""
    s = await planned_book(book, run_plan)

    def reject(options, prompt, services):
        data = respond(options, prompt, services)
        if (
            options.output_format["schema"]["title"] == "ContentReview"
            and chapter_in(prompt) == "index"
        ):
            data["errors"] = [
                dict(problem="【設計】【全体】目次", location="0.3", reason="根拠", fix="直す")
            ]
        return data

    await run(book, "write", reject)
    assert s.progress.progress().cover.status == "needs_human"
    await run(book, "write", respond)
    assert s.progress.progress().cover.status == "needs_human"
    monkeypatch.setattr(review_returns, "TOOL", "直した道具")
    await run(book, "write", respond)
    assert s.progress.progress().cover.status == "passed"


async def test_numbers_and_generated_lists(book, run_plan):
    s = await planned_book(book, run_plan)
    design = s.plan.latest_design()
    assert page_number(design["outline"], "appB") == "B"
    plan = chapter_plan(design, "appB")
    assert plan.chapter["scope"] == "計算量の一覧" and plan.detail["sections"][0]["id"] == "B.1"
    s.paths.chapter_dir("appB").mkdir(parents=True)
    s.paths.references_path("appB").write_text("キー\t題\t発行元と日付\tURL\t確認日\t補足\n")
    draft = "<h2>B.1　使い方</h2><h2>B.2　参考文献</h2>"
    s.paths.draft_path("appB").write_text(draft + "<!--ALL-REFERENCES-->")
    assert manuscript_problems(s.paths, "appB", []) == []
    s.paths.draft_path("appB").write_text(draft + "<ul></ul>")
    assert any("参考文献" in p for p in manuscript_problems(s.paths, "appB", []))
