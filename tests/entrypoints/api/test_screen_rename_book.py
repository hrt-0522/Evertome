"""本の設定で名前を変える（#72・#360）。"""

from urllib.parse import unquote

from evertome.common.files import read_json

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_rename_book_from_the_book_settings(page, server, library):
    book = library.create("仮の題", simulate=True)
    page.goto(f"{server.url}/books/{book.id}/settings")
    page.get_by_role("button", name="名前を変える").click()
    field = page.get_by_label("本の名前")
    field.fill("新しい題")
    page.get_by_role("button", name="保存", exact=True).click()
    page.get_by_role("navigation", name="パンくず").get_by_text("新しい題").wait_for()
    assert read_json(book.paths.meta_path)["display_name"] == "新しい題"
    assert unquote(page.url).endswith(f"/books/{book.id}/settings")
