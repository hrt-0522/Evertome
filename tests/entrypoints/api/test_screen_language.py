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


def test_book_overview_requirements_and_design_docs_in_english(page, server, library):
    """本の概要・Requirements・Design docs も英語になる（#436）。

    サーバーが返す文は #440 まで日本語のまま。
    """
    book = library.create("English book", simulate=True, book_id="english-book")
    page.goto(f"{server.url}/settings")
    page.get_by_role("group", name="表示する言語").get_by_role("radio", name="English").check()
    page.get_by_role("group", name="Display language").wait_for()

    page.goto(f"{server.url}/books/{book.id}")
    page.get_by_role("region", name="Your turn").wait_for()
    page.get_by_role("heading", name="The book-making loop").wait_for()
    page.get_by_role("list", name="Loop inside Write").get_by_text(
        "Reviewers", exact=True
    ).wait_for()
    page.get_by_role("list", name="Phases").get_by_text("Start requirements").wait_for()

    page.goto(f"{server.url}/books/{book.id}/requirements")
    page.get_by_role("region", name="Resources").wait_for()
    page.get_by_text("Conversation", exact=True).wait_for()

    page.goto(f"{server.url}/books/{book.id}/documents")
    page.get_by_text("No design docs yet").wait_for()


def test_review_pages_in_english(page, server, library):
    """Polish・Revisions・Decisions・Visited links も英語になる（#438）。"""
    book = library.create("Review book", simulate=True, book_id="review-book")
    page.goto(f"{server.url}/settings")
    page.get_by_role("group", name="表示する言語").get_by_role("radio", name="English").check()
    page.get_by_role("group", name="Display language").wait_for()
    base = f"{server.url}/books/{book.id}"

    page.goto(f"{base}/finish")
    page.get_by_text("Not polished yet").wait_for()
    page.goto(f"{base}/revisions")
    page.get_by_role("button", name="Add revision item").wait_for()
    page.goto(f"{base}/ledger")
    page.get_by_placeholder("Search decisions and values").wait_for()
    page.goto(f"{base}/links")
    page.get_by_text("raw run logs", exact=False).wait_for()


def test_deliver_pages_in_english(page, server, library):
    """Artifacts・Releases・Changelog・本の Settings も英語になる（#439）。"""
    book = library.create("Deliver book", simulate=True, book_id="deliver-book")
    page.goto(f"{server.url}/settings")
    page.get_by_role("group", name="表示する言語").get_by_role("radio", name="English").check()
    page.get_by_role("group", name="Display language").wait_for()
    base = f"{server.url}/books/{book.id}"

    page.goto(f"{base}/outputs")
    page.get_by_text("Read as HTML").wait_for()
    page.goto(f"{base}/releases")
    page.get_by_text("Version history", exact=True).wait_for()
    page.goto(f"{base}/changes")
    page.get_by_text("For each version record", exact=False).wait_for()
    page.goto(f"{base}/settings")
    page.get_by_role("button", name="Move book to trash").wait_for()
