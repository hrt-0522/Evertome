"""要件定義のページに、要件の変更の影響が出て、計画からやり直すを選べる（#62、#47 の D1）。"""

from book_fixtures import REQUIREMENTS, write_two_chapter_book

from textbook_creator.application import requirements_change
from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.entrypoints.bootstrap import open_book

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_choose_to_replan_after_the_assessment(page, server, library):
    book = library.create("変える本", simulate=True)
    write_two_chapter_book(book.root)
    services = open_book(book.root)
    services.intake.commit(REQUIREMENTS)
    services.intake.save_draft({**REQUIREMENTS, "in_scope": ["ループ", "MCP"]})
    services.intake.commit({**REQUIREMENTS, "in_scope": ["ループ", "MCP"]})
    # 見積もった記録（作り物の見積もりと同じ形）。画面のテストはイベントループの中なので直接書く
    record = {
        "version": 2,
        "previous": 1,
        "status": "assessed",
        "decision": "",
        **requirements_change.simulated_report(services).model_dump(),
    }
    write_json_atomic(requirements_change.record_path(services, 2), record)

    page.goto(f"{server.url}/books/{book.id}/requirements")
    panel = page.locator("[data-requirements-change='2']")
    panel.wait_for()
    assert "おすすめ：一部を直す" in panel.inner_text() and "ch01" in panel.inner_text()
    assert panel.get_by_role("button", name="一部を直す").is_enabled()
    panel.get_by_role("button", name="計画からやり直す").click()
    panel.get_by_text("計画からやり直すを選びました。").wait_for()
    assert requirements_change.latest_change(open_book(book.root))["decision"] == "whole"


def test_choose_a_partial_update(page, server, library):
    """一部を直すを押すと、裏で設計書を直し、欄が消える（#64）。"""
    book = library.create("一部を直す本", simulate=True)
    paths = write_two_chapter_book(book.root)
    design = read_json(paths.design_dir / "v001.json")
    design["parts"] = [
        {
            "part_id": "p1",
            "chapters": [
                {
                    "chapter_id": chapter_id,
                    "sections": [{"id": f"{number}.1", "title": "節", "points": ["a"]}],
                    "acceptance": ["読める"],
                }
                for number, chapter_id in ((1, "ch01"), (2, "ch02"))
            ],
        }
    ]
    write_json_atomic(paths.design_dir / "v001.json", design)
    services = open_book(book.root)
    services.intake.commit(REQUIREMENTS)
    services.intake.commit({**REQUIREMENTS, "in_scope": ["ループ", "MCP"]})
    record = {
        "version": 2,
        "previous": 1,
        "status": "assessed",
        "decision": "",
        **requirements_change.simulated_report(services).model_dump(),
    }
    write_json_atomic(requirements_change.record_path(services, 2), record)

    page.goto(f"{server.url}/books/{book.id}/requirements")
    panel = page.locator("[data-requirements-change='2']")
    panel.get_by_role("button", name="一部を直す").click()
    panel.wait_for(state="detached", timeout=30_000)
    assert open_book(book.root).plan.latest_design()["version"] == 2
    items = open_book(book.root).revisions.items()
    assert [(item.kind, item.pages) for item in items] == [("rewrite", ["ch01"])]
