"""全体の Settings で表示する言語を選ぶと、訳した画面が英語になり、読み込み直しても残る（#429）。"""

from .conftest import needs_chromium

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
