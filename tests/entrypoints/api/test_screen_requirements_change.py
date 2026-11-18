"""要件定義のページに、要件の変更の影響が出て、計画からやり直すを選べる（#62、#47 の D1）。"""

from book_fixtures import REQUIREMENTS, write_two_chapter_book

from textbook_creator.application import requirements_change
from textbook_creator.common.files import write_json_atomic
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

    page.goto(f"{server.url}/#/books/{book.id}/intake")
    panel = page.locator("[data-requirements-change='2']")
    panel.wait_for()
    assert "おすすめ：一部を直す" in panel.inner_text() and "ch01" in panel.inner_text()
    assert panel.get_by_role("button", name="一部を直す（準備中）").is_disabled()
    panel.get_by_role("button", name="計画からやり直す").click()
    panel.get_by_text("計画からやり直すを選びました。").wait_for()
    assert requirements_change.latest_change(open_book(book.root))["decision"] == "whole"
