"""章の一覧と章 1 つのページ（#359）：状態で絞り込み、章を開いて試行と判定・修正項目を見る。"""

from book_fixtures import write_two_chapter_book

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.progress import ProgressStore
from evertome.generation.application.revisions import add_human_revision
from evertome.generation.domain.book import ChapterProgress, Progress

from .conftest import needs_chromium

pytestmark = needs_chromium

ERROR = {"location": "2.1", "problem": "数が違う", "reason": "資料では 3", "fix": "3 にする"}


def make_book(library):
    book = library.create("章の本", simulate=True, book_id="chapter-book")
    write_two_chapter_book(book.root)
    ProgressStore(book.paths).save_progress(
        Progress(
            design_version="v001",
            chapters=[
                ChapterProgress(
                    id="ch01", title="はじめに", part_id="p1", plan_digest="", status="passed"
                ),
                ChapterProgress(
                    id="ch02",
                    title="数の話",
                    part_id="p1",
                    plan_digest="",
                    status="needs_human",
                    attempts=2,
                    note="内容の検査が合格にしていない",
                ),
                ChapterProgress(id="ch03", title="まとめ", part_id="p1", plan_digest=""),
            ],
        )
    )
    services = open_book(book.root)
    services.chapter_rounds.save_round_file("ch02", 1, 1, "writer", {"summary": "数を書いた"})
    services.chapter_rounds.save_round_file(
        "ch02", 1, 1, "content", {"passed": False, "errors": [ERROR]}
    )
    services.chapter_rounds.save_round_file("ch02", 1, 1, "citations", {"passed": True})
    add_human_revision(services, ["ch02"], "数を直す", request="", location="2.1")
    return book


def test_find_a_chapter_and_open_its_rounds_and_revisions(page, server, library):
    book = make_book(library)
    page.goto(f"{server.url}/books/{book.id}")
    nav = page.get_by_role("navigation", name="案内")
    nav.get_by_role("link", name="Chapters", exact=True).click()
    page.wait_for_url(f"**/books/{book.id}/chapters")

    table = page.get_by_role("table", name="章の一覧")
    table.get_by_role("link", name="数の話").wait_for()
    assert table.get_by_role("row").count() == 4  # 見出し＋3 章

    page.get_by_label("状態").select_option("needs_human")
    table.get_by_role("link", name="はじめに").wait_for(state="detached")
    assert table.get_by_role("row").count() == 2

    table.get_by_role("link", name="数の話").click()
    page.wait_for_url(f"**/books/{book.id}/chapters/ch02/draft")
    page.get_by_role("heading", name="数の話").wait_for()
    crumbs = page.get_by_role("navigation", name="パンくず")
    assert "Chapters" in crumbs.inner_text() and "ch02" in crumbs.inner_text()

    tabs = page.get_by_role("navigation", name="章の中のタブ")
    tabs.get_by_role("link", name="Attempts").click()
    page.wait_for_url("**/chapters/ch02/rounds")
    rounds = page.get_by_role("region", name="試行 1・周 1")
    rounds.get_by_text("数を書いた").wait_for()
    rounds.get_by_text("内容の検査：不合格").wait_for()
    rounds.get_by_text("数が違う").wait_for()
    rounds.get_by_text("出典の検査：合格").wait_for()

    tabs.get_by_role("link", name="Revisions").click()  # 左の案内の Revisions（本全体）とは別
    page.wait_for_url("**/chapters/ch02/revisions")
    page.get_by_text("数を直す").wait_for()


def test_unknown_chapter_says_so(page, server, library):
    book = make_book(library)
    page.goto(f"{server.url}/books/{book.id}/chapters/ch99/draft")
    page.get_by_text("章を読めませんでした").wait_for()
