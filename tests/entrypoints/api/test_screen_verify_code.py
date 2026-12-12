"""本の設定で、コードの検証を入れる（#68・#360）。"""

from textbook_creator.common.files import read_json

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_turn_on_code_verification(page, server, library):
    book = library.create("検証する本", simulate=True)
    page.goto(f"{server.url}/books/{book.id}/settings")
    toggle = page.get_by_label("章のコードをサンドボックスで動かして確かめる")
    toggle.wait_for()
    assert not toggle.is_checked()
    toggle.check()
    page.wait_for_function(
        "() => document.querySelector('input[data-verify-code]')?.checked === true"
    )
    page.wait_for_timeout(300)
    assert read_json(book.paths.meta_path)["verify_code"] is True


def test_add_a_data_domain_for_the_verifier(page, server, library):
    book = library.create("データを取る本", simulate=True)
    page.goto(f"{server.url}/books/{book.id}/settings")
    page.get_by_label("章のコードをサンドボックスで動かして確かめる").check()
    domains = page.locator("textarea[data-verify-domains]")
    domains.wait_for()
    domains.fill("www.aozora.gr.jp")
    page.get_by_role("button", name="保存", exact=True).click()
    page.wait_for_function(
        "() => { const box = document.querySelector('textarea[data-verify-domains]');"
        " return box?.value === 'www.aozora.gr.jp' && !box.disabled; }"
    )
    page.wait_for_timeout(300)
    assert read_json(book.paths.meta_path)["verify_domains"] == ["www.aozora.gr.jp"]
    domains.fill("https://www.aozora.gr.jp/cards")
    page.get_by_role("button", name="保存", exact=True).click()
    page.get_by_text("書き方が正しくありません").wait_for()
    assert read_json(book.paths.meta_path)["verify_domains"] == ["www.aozora.gr.jp"]
