"""修正のページから「章を書き直す」項目を足す（#41 の ②）。"""

from book_fixtures import write_two_chapter_book

from textbook_creator.common.files import write_json_atomic
from textbook_creator.entrypoints.bootstrap import open_book

from .conftest import needs_chromium

pytestmark = needs_chromium


def finished_book(library):
    book = library.create("書き直す本", simulate=True)
    write_two_chapter_book(book.root)
    write_json_atomic(book.paths.finish_state_path, {"status": "completed"})
    return book


def test_add_a_rewrite_item_for_one_chapter(page, server, library):
    book = finished_book(library)
    page.goto(f"{server.url}/books/{book.id}/revisions")
    page.get_by_role("button", name="修正項目を足す").click()
    page.get_by_role("button", name="章を書き直す", exact=True).click()

    form = page.locator("form", has_text="書き直す章")
    # 章と表紙の本文（#80）だけを出し、1 つだけ選べる（付録は出さない）
    assert form.get_by_role("button", name="表紙").count() == 1
    choices = form.locator("[data-page]")
    assert choices.count() == 3
    choices.nth(1).click()
    choices.nth(2).click()  # 選び直すと、前の章は外れる
    assert form.locator("[data-page][aria-pressed=true]").count() == 1
    form.get_by_placeholder("なぜ書き直すか（執筆役に渡します）").fill("構成から書き直したい")
    form.get_by_role("button", name="足す").click()
    form.wait_for(state="detached")  # 足したら欄を閉じる

    item = open_book(book.root).revisions.items()[0]
    assert (item.kind, item.pages, item.status) == ("rewrite", ["ch02"], "accepted")
    page.get_by_role("button", name="すべての修正項目を見る").click()  # 採用はループの仕事
    page.get_by_role("button", name="すべて 1").click()
    card = page.locator("[data-revision]", has_text="構成から書き直したい")
    card.wait_for()
    assert card.get_by_text("章を書き直す").count() == 1


def test_a_plain_item_is_still_a_fix(page, server, library):
    book = finished_book(library)
    page.goto(f"{server.url}/books/{book.id}/revisions")
    page.get_by_role("button", name="修正項目を足す").click()
    form = page.locator("form", has_text="直すページ")
    form.get_by_role("button", name="表紙").click()
    form.get_by_placeholder("何が問題か").fill("表紙の題が古い")
    form.get_by_role("button", name="足す").click()
    form.wait_for(state="detached")
    assert open_book(book.root).revisions.items()[0].kind == "fix"
