"""全体の Settings で表示する言語を選ぶと、訳した画面が英語になり、読み込み直しても残る（#429）。"""

import re

from .conftest import needs_chromium

JAPANESE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")

pytestmark = needs_chromium


def test_choose_english_in_settings(page, server):
    page.goto(f"{server.url}/settings")
    language = page.get_by_role("group", name="表示する言語")
    language.wait_for()
    language.get_by_role("radio", name="English").check()

    page.get_by_role("group", name="Display language").wait_for()
    page.get_by_role("navigation", name="Navigation").wait_for()  # 外枠も英語
    assert page.evaluate("document.documentElement.lang") == "en"

    page.reload()
    page.get_by_text("Settings shared by all books.").wait_for()
    assert page.get_by_role("radio", name="English").is_checked()

    page.get_by_role("radio", name="日本語").check()
    page.get_by_role("navigation", name="案内").wait_for()
    assert page.evaluate("document.documentElement.lang") == "ja"


def test_first_language_follows_the_browser(server):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        english = browser.new_page(locale="en-US")
        english.goto(f"{server.url}/settings")
        english.get_by_role("group", name="Display language").wait_for()
        assert english.evaluate("document.documentElement.lang") == "en"
        browser.close()


def test_global_pages_in_english(page, server):
    """Books・Status・Traces の本文も英語になる（#435）。"""
    page.goto(f"{server.url}/settings")
    page.get_by_role("group", name="表示する言語").get_by_role("radio", name="English").check()
    page.get_by_role("group", name="Display language").wait_for()

    page.goto(f"{server.url}/books")
    page.get_by_role("button", name="New book").wait_for()

    page.goto(f"{server.url}/status")
    page.get_by_text("Every book's current phase and place", exact=False).wait_for()

    page.goto(f"{server.url}/traces")
    page.get_by_text("Traces per unit of work", exact=False).wait_for()

    for path in ["/books", "/status", "/traces"]:
        page.goto(f"{server.url}{path}")
        page.get_by_role("navigation", name="Navigation").wait_for()
        page.wait_for_load_state("networkidle")
        text = page.locator("main").inner_text()
        assert not JAPANESE.search(text), f"{path} に日本語が残っている：{text}"
