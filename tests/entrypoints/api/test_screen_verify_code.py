"""本の画面で、コードの検証を入れる（#68）。"""

from textbook_creator.common.files import read_json

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_turn_on_code_verification(page, server, library):
    book = library.create("検証する本", simulate=True)
    page.goto(f"{server.url}/#/books/{book.id}")
    toggle = page.get_by_label("章のコードをサンドボックスで動かして確かめる")
    toggle.wait_for()
    assert not toggle.is_checked()
    toggle.check()
    page.wait_for_function(
        "() => document.querySelector('input[data-verify-code]')?.checked === true"
    )
    page.wait_for_timeout(300)
    assert read_json(book.paths.meta_path)["verify_code"] is True
