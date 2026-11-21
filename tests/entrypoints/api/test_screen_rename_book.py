"""本のトップで名前を変える（#72）。"""

from urllib.parse import unquote

from textbook_creator.common.files import read_json

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_rename_book_from_the_book_page(page, server, library):
    book = library.create("仮の題", simulate=True)
    page.goto(f"{server.url}/#/books/{book.id}")
    page.get_by_role("button", name="名前を変える").click()
    field = page.get_by_label("本の名前")
    field.fill("新しい題")
    page.get_by_role("button", name="保存").click()
    page.get_by_role("heading", name="新しい題").wait_for()
    assert read_json(book.paths.meta_path)["display_name"] == "新しい題"
    assert unquote(page.url).endswith(f"#/books/{book.id}")
