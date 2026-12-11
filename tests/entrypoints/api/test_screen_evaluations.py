"""成果物のページから、公開に出ている本を採点する（#356。評価の移り方 4）。"""

from .conftest import needs_chromium
from .test_evaluations_api import published_book

pytestmark = needs_chromium


def test_machine_grading_from_the_outputs_page(page, server, library):
    book, version = published_book(library)
    page.goto(f"{server.url}/#/books/{book.id}/outputs")
    page.get_by_text("まだ採点していません。").wait_for()
    # このサーバーには LLM の採点役がつながっていないので、LLM のボタンは押せない
    assert page.get_by_role("button", name="LLM で採点する").is_disabled()
    page.get_by_text("このサーバーでは LLM の採点役を動かせません。").wait_for()

    page.get_by_role("button", name="機械で採点する").click()
    table = page.get_by_role("table", name="本文の機械の物差しの結果")
    table.wait_for()
    assert "ch01" in table.inner_text()
    assert table.get_by_text("合格").count() == 3
    page.get_by_text(f"本のバージョン {version[:7]}").first.wait_for()
