"""Console Home（#515、ADR 0097）：全部の本と 4 つの基盤の今を 1 枚で見せ、そこから中へ入る。"""

from .conftest import needs_chromium
from .test_screen_narrow_and_axe import axe_violations

pytestmark = needs_chromium


def test_console_home_shows_every_book_and_leads_into_each_platform(page, server, library):
    library.create("一冊め", simulate=True, book_id="first-book")
    library.create("二冊め", simulate=True, book_id="second-book")
    page.goto(server.url)
    page.get_by_role("heading", name="Console Home").wait_for()

    # 2 冊とも要件定義の質問を待っている＝あなたの番が 2 つ
    page.get_by_text("あなたの番はありません").wait_for(state="detached")
    main = page.get_by_role("main")
    main.get_by_role("link", name="一冊め").first.wait_for()
    main.get_by_role("link", name="二冊め").first.wait_for()
    assert axe_violations(page) == []

    # 基盤のカードから基盤のページへ
    main.get_by_role("link", name="Observability").first.click()
    page.wait_for_url("**/observability")


def test_console_home_remembers_recently_opened_books(page, server, library):
    library.create("一冊め", simulate=True, book_id="first-book")
    page.goto(f"{server.url}/books/first-book")
    page.get_by_role("heading", name="一冊め").first.wait_for()
    page.goto(server.url)
    recent = page.get_by_role("region", name="最近開いた本")
    recent.get_by_role("link", name="一冊め").wait_for()
