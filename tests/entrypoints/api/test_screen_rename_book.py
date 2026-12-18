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


def test_source_settings(page, server, library):
    book = library.create("限定", simulate=True)
    page.goto(f"{server.url}/books/{book.id}/settings")
    page.get_by_label("情報源を限定する").check(timeout=4000)
    page.get_by_role("button", name="Web を追加").click()
    page.get_by_label("URL またはホスト").fill("docs.example.com")
    page.get_by_role("button", name="情報源を保存").click()
    page.get_by_text("情報源を保存しました").wait_for()
    page.reload()
    assert page.get_by_label("URL またはホスト").input_value() == "docs.example.com"
