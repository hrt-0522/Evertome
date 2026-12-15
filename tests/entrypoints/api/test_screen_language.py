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
    page.get_by_role("list", name="Phases", exact=True).get_by_text("Your turn").wait_for()
    page.get_by_role("region", name="This book in numbers").get_by_text(
        "First-pass rate"
    ).wait_for()
    page.get_by_text("Detailed loop diagram").click()  # 詳しい図はたたんである（#513）
    page.get_by_role("heading", name="The book-making loop").wait_for()
    page.get_by_role("list", name="Loop inside Write").get_by_text(
        "Reviewers", exact=True
    ).wait_for()
    page.get_by_role("list", name="Phases (detailed diagram)").get_by_text(
        "Start requirements"
    ).wait_for()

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
    page.get_by_role("region", name="Production", exact=True).wait_for()
    page.goto(f"{base}/changes")
    page.get_by_text("For each version record", exact=False).wait_for()
    page.goto(f"{base}/settings")
    page.get_by_role("button", name="Move book to trash").wait_for()


def book_with_statuses(library):
    """合格の章・要確認の章と、あなたの判断を待つ修正項目がある本。"""
    from book_fixtures import write_two_chapter_book

    from evertome.entrypoints.bootstrap import open_book
    from evertome.generation.adapters.storage.progress import ProgressStore
    from evertome.generation.domain.book import ChapterProgress, Progress

    book = library.create("Status words", simulate=True, book_id="status-words")
    write_two_chapter_book(book.root)
    from evertome.generation.domain.node_notes import note, put_note

    chapters = [
        ChapterProgress(id="ch01", title="One", part_id="p1", plan_digest="", status="passed"),
        ChapterProgress(
            id="ch02", title="Two", part_id="p1", plan_digest="", status="needs_human", attempts=2
        ),
    ]
    # 章のメモは決まった文の code と値で残す（#470）
    put_note(chapters[0], note("chapter_passed_conflicts", count=2))
    put_note(chapters[1], note("session_gave_up"))
    ProgressStore(book.paths).save_progress(Progress(design_version="v001", chapters=chapters))
    store = open_book(book.root).revisions
    item = store.add("human", ["ch01"], "Arrow points the wrong way", request="Flip it")
    store.start_fixing(item.id)
    store.finish(item.id, fixed=False, note="", max_attempts=1)
    return book


def test_words_the_server_returns_by_id_in_english(page, server, library):
    """状態・あなたの番・出どころ・修正のページの名前は、ID から英語にする（#440）。"""
    book = book_with_statuses(library)
    page.goto(f"{server.url}/settings")
    page.get_by_role("group", name="表示する言語").get_by_role("radio", name="English").check()
    page.get_by_role("group", name="Display language").wait_for()
    base = f"{server.url}/books/{book.id}"

    page.goto(f"{server.url}/status")
    page.get_by_text("Triage revisions", exact=False).first.wait_for()
    page.get_by_text("Not set up").first.wait_for()  # 控え

    page.goto(f"{base}/chapters")
    page.get_by_role("table").get_by_text("Needs review").wait_for()
    page.get_by_role("table").get_by_text("Passed", exact=True).wait_for()
    page.get_by_text("2 candidates conflicted with the ledger", exact=False).wait_for()
    page.get_by_text("The agent session kept failing", exact=False).wait_for()

    page.goto(f"{base}/revisions")
    page.get_by_text("You", exact=True).first.wait_for()  # 出どころ
    page.get_by_text("Chapter 1", exact=False).first.wait_for()  # 修正のページの名前
    page.get_by_text("History: Needs review", exact=False).wait_for()  # 履歴の code（#466）

    for path in [f"{server.url}/status", f"{base}/chapters", f"{base}"]:
        page.goto(path)
        page.wait_for_load_state("networkidle")
        text = page.locator("main").inner_text()
        assert not JAPANESE.search(text), f"{path} に日本語が残っている：{text}"


def test_requirements_fields_and_design_doc_words_in_english(page, server, library):
    """要件書の項目・最初の質問・検査の文と、設計書の見出しも英語になる（#460）。"""
    from book_fixtures import write_two_chapter_book

    book = library.create("Requirements words", simulate=True, book_id="requirements-words")
    write_two_chapter_book(book.root)
    page.goto(f"{server.url}/settings")
    page.get_by_role("group", name="表示する言語").get_by_role("radio", name="English").check()
    page.get_by_role("group", name="Display language").wait_for()
    base = f"{server.url}/books/{book.id}"

    page.goto(f"{base}/requirements")
    page.get_by_text("What technical book would you like to make?", exact=False).wait_for()
    page.get_by_text("“Theme” is empty").wait_for()
    page.wait_for_load_state("networkidle")
    text = page.locator("main").inner_text()
    assert not JAPANESE.search(text), f"Requirements に日本語が残っている：{text}"

    page.goto(f"{base}/documents")
    page.get_by_role("heading", name="Contents").wait_for()
    page.get_by_text("Design doc v001 (from requirements v001)").wait_for()
